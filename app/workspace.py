"""Authenticated, loopback-only workspace for a model-enabled dashboard."""
import argparse
import getpass
import hashlib
import json
import math
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

HERE = Path(__file__).resolve().parent
DATABASE = HERE.parent / 'artifacts' / 'workspace' / 'records.sqlite'
COOKIE = 'credit_workspace'
SESSION_SECONDS = 8 * 3600
ROLES = ('officer', 'reviewer')
MAX_ID = 2**63 - 1  # Largest integer SQLite can store.
Before = Annotated[int, Query(ge=0, le=MAX_ID)]
Number = Annotated[int, Query(ge=1, le=MAX_ID)]
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    name TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('officer','reviewer')),
    salt BLOB NOT NULL, password_hash BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
    digest TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users(name),
    nonce TEXT NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS applications(
    id INTEGER PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(name),
    request_id TEXT NOT NULL, payload TEXT NOT NULL,
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(owner, request_id)
);
CREATE TABLE IF NOT EXISTS review_events(
    application INTEGER NOT NULL REFERENCES applications(id),
    version INTEGER NOT NULL,
    actor TEXT NOT NULL REFERENCES users(name),
    status TEXT NOT NULL CHECK(status IN ('Pending','Clarification requested','Approved','Declined')),
    note TEXT NOT NULL,
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(application, version)
);
CREATE VIEW IF NOT EXISTS application_queue AS
    SELECT a.id, a.owner, a.created, COALESCE((
        SELECT e.status FROM review_events e WHERE e.application=a.id
        ORDER BY e.version DESC LIMIT 1
    ), 'Draft') AS status FROM applications a;
CREATE TABLE IF NOT EXISTS revisions(
    parent INTEGER PRIMARY KEY REFERENCES applications(id),
    child INTEGER NOT NULL UNIQUE REFERENCES applications(id),
    version INTEGER NOT NULL,
    reason TEXT NOT NULL,
    CHECK(parent < child)
);
CREATE VIEW IF NOT EXISTS revision_queue AS
    SELECT q.id, q.owner, q.created, prev.parent, following.child,
           CASE WHEN following.child IS NULL THEN q.status ELSE 'Superseded' END AS status
    FROM application_queue q
    LEFT JOIN revisions prev ON prev.child=q.id
    LEFT JOIN revisions following ON following.parent=q.id;
CREATE TABLE IF NOT EXISTS audit(
    id INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL,
    application INTEGER REFERENCES applications(id),
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        with db:
            yield db
    finally:
        db.close()


def initialise(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with connect(path) as db:
        db.executescript(SCHEMA)
    if os.name == 'posix':
        path.chmod(0o600)


def log(db, actor, action, application=None):
    db.execute('INSERT INTO audit(actor, action, application) VALUES (?,?,?)',
               (actor, action, application))


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3, maxmem=67108864)


def create_user(path, name, role, password):
    if not re.fullmatch(r'[a-zA-Z0-9_.-]{1,48}', name) or role not in ROLES:
        raise ValueError('Use a valid role and 1–48 letters, digits, dots, underscores or hyphens.')
    if not 12 <= len(password) <= 256:
        raise ValueError('Use a password of 12–256 characters.')
    salt = secrets.token_bytes(16)
    with connect(path) as db:
        db.execute('INSERT INTO users VALUES (?,?,?,?)', (name, role, salt, derive(password, salt)))
        log(db, name, 'Account created')


def validate_application(payload, model):
    if not isinstance(payload, dict) or set(payload) != {'inputs', 'instalment'}:
        raise HTTPException(400, 'Expected application inputs and a monthly instalment.')
    values = payload['inputs']
    if not isinstance(values, dict) or set(values) != set(model['fields']) | set(model['categories']):
        raise HTTPException(400, 'Provide exactly the model input fields.')
    for field, choices in model['categories'].items():
        if values[field] not in choices:
            raise HTTPException(400, f'Invalid selection for {field}.')
    amounts = {'annual_inc', 'loan_amnt', 'instalment', 'dti', 'revol_bal', 'revol_util'}
    for key in [*model['fields'], 'instalment']:
        value = payload['instalment'] if key == 'instalment' else values[key]
        if type(value) not in (float, int) or not 0 <= value <= 2**53 - 1 or not math.isfinite(value):
            raise HTTPException(400, f'Invalid value for {key}.')
        if key in ('loan_amnt', 'instalment') and not 0.01 <= value <= 1e9:
            raise HTTPException(400, f'Invalid dollar amount for {key}.')
        if key == 'fico_midpoint':
            valid = 300 <= value <= 850 and value * 2 == int(value * 2)
        elif key in amounts:
            valid = round(value, 2) == value
        else:
            valid = int(value) == value
        if not valid:
            raise HTTPException(400, f'Check the range or precision of {key}.')
    if values['open_acc'] > values['total_acc']:
        raise HTTPException(400, 'Open accounts cannot exceed total accounts.')


def session_digest(request):
    return hashlib.sha256(request.cookies.get(COOKIE, '').encode()).hexdigest()


def identity(db, request, *, page=False):
    user = db.execute("""SELECT name, role, nonce, expires FROM sessions JOIN users ON username=name
                         WHERE digest=? AND expires>?""", (session_digest(request), int(time.time()))).fetchone()
    if not user or (not page and request.headers.get('x-workspace') != user['nonce']):
        raise HTTPException(401, 'Sign in again.')
    return user


TRANSITIONS = {
    'submit': ('officer', 'Draft', 'Pending', 'Application submitted'),
    'respond': ('officer', 'Clarification requested', 'Pending', 'Clarification supplied'),
    'clarify': ('reviewer', 'Pending', 'Clarification requested', 'Clarification requested'),
    'approve': ('reviewer', 'Pending', 'Approved', 'Application approved'),
    'decline': ('reviewer', 'Pending', 'Declined', 'Application declined'),
}


def visible_record(db, user, record_id):
    if not 0 < record_id <= MAX_ID:
        raise HTTPException(404, 'Application unavailable.')
    row = db.execute("""SELECT payload FROM applications WHERE id=?
        AND (owner=? OR ?='reviewer')""", (record_id, user['name'], user['role'])).fetchone()
    if not row:
        raise HTTPException(404, 'Application unavailable.')
    return row


def review_history(db, record_id):
    rows = db.execute("""SELECT version,actor,status,note,created FROM review_events
                         WHERE application=? ORDER BY version""", (record_id,))
    return [dict(row) for row in rows]


def case_timeline(db, user, record_id):
    """Read the entire linked case in workflow order, even when timestamps tie."""
    visible_record(db, user, record_id)
    # Each revision has exactly one predecessor and IDs increase along a chain.
    rows = db.execute("""
        WITH RECURSIVE earlier(id) AS (
            SELECT ?
            UNION ALL
            SELECT r.parent FROM revisions r JOIN earlier ON r.child=earlier.id
        ), chain(id) AS (
            SELECT min(id) FROM earlier
            UNION ALL
            SELECT r.child FROM revisions r JOIN chain ON r.parent=chain.id
        )
        SELECT a.id,a.owner,a.created,a.payload,r.parent,r.reason,
               e.version,e.actor,e.status,e.note,e.created AS reviewed
        FROM chain JOIN applications a ON a.id=chain.id
        LEFT JOIN revisions r ON r.child=a.id
        LEFT JOIN review_events e ON e.application=a.id
        ORDER BY a.id,e.version
    """, (record_id,))
    versions = []
    previous = None
    for row in rows:
        if not versions or versions[-1]['id'] != row['id']:
            # Reject inconsistent links rather than expose another officer's history.
            if versions and row['owner'] != versions[0]['owner']:
                raise HTTPException(404, 'Application unavailable.')
            payload = json.loads(row['payload'])
            fields = {**payload['inputs'], 'instalment': payload['instalment']}
            changes = []
            if previous is not None:
                versions[-1]['status'] = 'Superseded'
                changes = [key for key, value in fields.items() if previous.get(key) != value]
            previous = fields
            versions.append({
                'id': row['id'], 'owner': row['owner'], 'created': row['created'],
                'parent': row['parent'], 'reason': row['reason'], 'changes': changes,
                'status': 'Draft', 'events': [],
            })
        if row['version'] is not None:
            action = row['status']
            if action == 'Pending':
                action = 'Submitted' if row['version'] == 1 else 'Responded and resubmitted'
            versions[-1]['status'] = row['status']
            versions[-1]['events'].append({
                'action': action, 'actor': row['actor'], 'created': row['reviewed'], 'note': row['note'],
            })
    return versions


def case_list(db, user, before, status, application):
    """One row per linked case, described by its newest version."""
    # A case with mixed owners is left out, as the timeline refuses to open it.
    rows = db.execute("""
        WITH RECURSIVE member(latest,id) AS (
            SELECT id,id FROM revision_queue
            WHERE child IS NULL AND (owner=:name OR :role='reviewer')
              AND (:before=0 OR id<:before) AND (:status='' OR status=:status)
            UNION ALL
            SELECT member.latest,r.parent FROM revisions r JOIN member ON r.child=member.id
        ), cases AS (
            SELECT latest,min(member.id) AS first,count(*) AS versions
            FROM member JOIN applications a ON a.id=member.id
            GROUP BY latest
            HAVING count(DISTINCT a.owner)=1
               AND (:application IS NULL OR sum(member.id=:application))
            ORDER BY latest DESC LIMIT 21
        )
        SELECT q.id,q.owner,q.created,q.status,cases.first,cases.versions
        FROM cases JOIN revision_queue q ON q.id=cases.latest ORDER BY q.id DESC
    """, {'name': user['name'], 'role': user['role'], 'before': before, 'status': status,
          'application': application})
    return [dict(row) for row in rows]


def revision_details(db, user, record_id):
    link = db.execute('SELECT parent,reason FROM revisions WHERE child=?', (record_id,)).fetchone()
    following = db.execute('SELECT child FROM revisions WHERE parent=?', (record_id,)).fetchone()
    details = {'child': following['child'] if following else None}
    if link:
        source = visible_record(db, user, link['parent'])
        details.update(parent=link['parent'], reason=link['reason'], original=json.loads(source['payload']))
    return details


def parse_revision(value):
    if not isinstance(value, dict) or set(value) != {'parent', 'version', 'reason'}:
        raise HTTPException(400, 'Provide the original application, review version and reason.')
    parent, version, reason = value['parent'], value['version'], value['reason']
    if type(parent) is not int or not 0 < parent < 2**63 or type(version) is not int or version < 0:
        raise HTTPException(400, 'Invalid original application or review version.')
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 1000:
        raise HTTPException(400, 'Explain the correction in up to 1,000 characters.')
    return (parent, version, reason.strip())


def check_revision(db, user, revision, body):
    parent, version, _ = revision
    source = visible_record(db, user, parent)
    state = db.execute('SELECT status FROM revision_queue WHERE id=?', (parent,)).fetchone()
    if state['status'] not in ('Draft', 'Clarification requested') or version != len(review_history(db, parent)):
        raise HTTPException(409, 'This application has changed or cannot be revised. Reopen it in Records.')
    if json.loads(source['payload']) == body:
        raise HTTPException(400, 'Change at least one application value before saving a revision.')


def record_action(db, user, record_id, body):
    visible_record(db, user, record_id)
    if db.execute('SELECT 1 FROM revisions WHERE parent=?', (record_id,)).fetchone():
        raise HTTPException(409, 'This application was superseded. Open the newer version in Records.')
    action = body.get('action')
    note = body.get('note', '')
    version = body.get('version')
    if not isinstance(action, str) or action not in TRANSITIONS:
        raise HTTPException(400, 'Choose a review action.')
    role, required, status, label = TRANSITIONS[action]
    if user['role'] != role:
        raise HTTPException(403, 'This action requires a different role.')
    if type(version) is not int or version < 0:
        raise HTTPException(400, 'A valid review version is required.')
    if not isinstance(note, str) or len(note) > 1000 or (action != 'submit' and not note.strip()):
        raise HTTPException(400, 'Enter feedback of up to 1,000 characters.')
    note = note.strip()
    events = review_history(db, record_id)
    current = events[-1]['status'] if events else 'Draft'
    if version < len(events):
        # A repeated request for the same transition returns the latest history.
        previous = events[version - 1]['status'] if version else 'Draft'
        event = events[version]
        if (previous == required and event['status'] == status and
                event['actor'] == user['name'] and event['note'] == note):
            return events
    if version != len(events) or current != required:
        raise HTTPException(409, 'The review has changed. Reopen the application in Records.')
    db.execute("""INSERT INTO review_events(application,version,actor,status,note)
                  VALUES(?,?,?,?,?)""", (record_id, version + 1, user['name'], status, note))
    log(db, user['name'], label, record_id)
    return review_history(db, record_id)


def create_app(path, dashboard):
    initialise(path)
    try:
        data, _ = json.JSONDecoder().raw_decode(dashboard.split('const data = ', 1)[1])
        model = data['scoring']
    except (IndexError, KeyError, ValueError, TypeError) as exc:
        raise ValueError('Choose the HTML file produced by app/build.py.') from exc
    if not model or '/*WORKSPACE*/' not in dashboard:
        raise ValueError('Build a new dashboard with --model before starting the workspace.')
    login = (HERE / 'login.html').read_text(encoding='utf-8')
    client = (HERE / 'workspace.js').read_text(encoding='utf-8')
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware('http')
    async def local_only(request, call_next):
        origin = request.headers.get('origin')
        if origin and origin != 'http://' + request.headers.get('host', ''):
            return JSONResponse({'detail': 'Local requests only.'}, 403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Content-Security-Policy'] = (
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1'])

    @app.get('/', response_class=HTMLResponse)
    def home(request: Request):
        with connect(path) as db:
            try:
                user = identity(db, request, page=True)
            except HTTPException:
                return login
        session = json.dumps(dict(user))
        return dashboard.replace('/*WORKSPACE*/', 'const account = ' + session + ';\n' + client)

    @app.post('/login')
    def sign_in(request: Request, body: dict):
        name, password = body.get('name'), body.get('password')
        if request.headers.get('x-workspace') != 'login':
            raise HTTPException(403, 'Use the sign-in form.')
        if not isinstance(name, str) or not isinstance(password, str) or len(password) > 256:
            raise HTTPException(400, 'Invalid sign-in details.')
        with connect(path) as db:
            row = db.execute('SELECT * FROM users WHERE name=?', (name,)).fetchone()
            check = derive(password, row['salt'] if row else bytes(16))
            if not row or not secrets.compare_digest(check, row['password_hash']):
                log(db, row['name'] if row else 'Unknown account', 'Sign-in failed')
                return JSONResponse({'detail': 'Incorrect username or password.'}, 401)
            token = secrets.token_urlsafe(32)
            digest = hashlib.sha256(token.encode()).hexdigest()
            now = int(time.time())
            db.execute('DELETE FROM sessions WHERE expires<=? OR digest=?', (now, session_digest(request)))
            db.execute('INSERT INTO sessions VALUES (?,?,?,?)',
                       (digest, name, secrets.token_hex(24), now + SESSION_SECONDS))
            log(db, name, 'Signed in')
        response = JSONResponse({'ok': True})
        response.set_cookie(COOKIE, token, httponly=True, samesite='strict', max_age=SESSION_SECONDS)
        return response

    @app.post('/logout')
    def sign_out(request: Request):
        with connect(path) as db:
            db.execute('BEGIN IMMEDIATE')
            user = identity(db, request)
            db.execute('DELETE FROM sessions WHERE digest=?', (session_digest(request),))
            log(db, user['name'], 'Signed out')
        response = JSONResponse({'ok': True})
        response.delete_cookie(COOKIE)
        return response

    @app.post('/applications')
    def save(request: Request, body: dict):
        with connect(path) as db:
            db.execute('BEGIN IMMEDIATE')
            user = identity(db, request)
            if user['role'] != 'officer':
                raise HTTPException(403, 'Only officers can save applications.')
            key = request.headers.get('idempotency-key', '')
            if not re.fullmatch('[a-f0-9]{32}', key):
                raise HTTPException(400, 'Missing save identifier.')
            revision = parse_revision(body.pop('revision')) if 'revision' in body else None
            validate_application(body, model)
            payload = json.dumps(body, sort_keys=True, allow_nan=False)
            owner = user['name']
            old = db.execute('SELECT id,payload FROM applications WHERE owner=? AND request_id=?',
                             (owner, key)).fetchone()
            if old:
                link = db.execute('SELECT parent,version,reason FROM revisions WHERE child=?',
                                  (old['id'],)).fetchone()
                if old['payload'] != payload or (tuple(link) if link else None) != revision:
                    raise HTTPException(409, 'Save identifier already used.')
                return {'id': old['id']}
            if revision:
                check_revision(db, user, revision, body)
            cursor = db.execute('INSERT INTO applications(owner,request_id,payload) VALUES(?,?,?)',
                                (owner, key, payload))
            if revision:
                db.execute('INSERT INTO revisions(child,parent,version,reason) VALUES(?,?,?,?)',
                           (cursor.lastrowid, *revision))
                log(db, owner, 'Application superseded', revision[0])
                log(db, owner, 'Revision created', cursor.lastrowid)
            log(db, owner, 'Application saved', cursor.lastrowid)
            return {'id': cursor.lastrowid}

    @app.get('/applications')
    def records(request: Request, before: Before = 0, status: str = ""):
        with connect(path) as db:
            user = identity(db, request)
            rows = db.execute("""SELECT id,owner,created,status,parent,child FROM revision_queue
                WHERE (owner=? OR ?='reviewer') AND (?=0 OR id<?)
                AND (?='' OR status=?) ORDER BY id DESC LIMIT 21""",
                (user['name'], user['role'], before, before, status, status)).fetchall()
            log(db, user['name'], 'Applications listed')
            return [dict(row) for row in rows]

    @app.get('/cases')
    def cases(request: Request, before: Before = 0, status: str = "", application: Number | None = None):
        with connect(path) as db:
            user = identity(db, request)
            rows = case_list(db, user, before, status, application)
            log(db, user['name'], 'Cases listed')
            return rows

    @app.get('/applications/{record_id}')
    def read(request: Request, record_id: int, with_review: bool = False):
        with connect(path) as db:
            user = identity(db, request)
            row = visible_record(db, user, record_id)
            log(db, user['name'], 'Application opened', record_id)
            result = json.loads(row['payload'])
            if with_review:
                result['history'] = review_history(db, record_id)
                result['revision'] = revision_details(db, user, record_id)
            return result

    @app.get('/applications/{record_id}/timeline')
    def timeline(request: Request, record_id: int):
        with connect(path) as db:
            db.execute('BEGIN IMMEDIATE')
            user = identity(db, request)
            versions = case_timeline(db, user, record_id)
            log(db, user['name'], 'Case timeline opened', record_id)
            return versions

    @app.post('/applications/{record_id}/review')
    def review(request: Request, record_id: int, body: dict):
        with connect(path) as db:
            # Serialise version checks and decisions, even across two reviewer sessions.
            db.execute('BEGIN IMMEDIATE')
            user = identity(db, request)
            return record_action(db, user, record_id, body)

    @app.get('/audit')
    def history(request: Request, before: Before = 0):
        with connect(path) as db:
            user = identity(db, request)
            if user['role'] != 'reviewer':
                raise HTTPException(403, 'Reviewer access required.')
            rows = db.execute("""SELECT * FROM audit WHERE (?=0 OR id<?)
                                 ORDER BY id DESC LIMIT 21""", (before, before)).fetchall()
            log(db, user['name'], 'Audit opened')
            return [dict(row) for row in rows]

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    add = commands.add_parser('add-user')
    add.add_argument('name')
    add.add_argument('role', choices=ROLES)
    serve = commands.add_parser('serve')
    serve.add_argument('dashboard', type=Path)
    args = parser.parse_args()
    if args.command == 'add-user':
        password = getpass.getpass('Password (12–256 characters): ')
        if password != getpass.getpass('Repeat password: '):
            parser.error('Passwords differ.')
        initialise(DATABASE)
        try:
            create_user(DATABASE, args.name, args.role, password)
        except sqlite3.IntegrityError:
            parser.error('Username already exists.')
        except ValueError as exc:
            parser.error(str(exc))
        print('Account created.')
    else:
        try:
            app = create_app(DATABASE, args.dashboard.read_text(encoding='utf-8'))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        with connect(DATABASE) as db:
            if not db.execute('SELECT 1 FROM users LIMIT 1').fetchone():
                parser.error('Create an account first with python app/workspace.py add-user NAME officer')
        uvicorn.run(app, host='127.0.0.1', port=8765, proxy_headers=False, access_log=False)


if __name__ == '__main__':
    main()
