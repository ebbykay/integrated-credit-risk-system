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

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

HERE = Path(__file__).resolve().parent
DATABASE = HERE.parent / 'artifacts' / 'workspace' / 'records.sqlite'
COOKIE = 'credit_workspace'
SESSION_SECONDS = 8 * 3600
ROLES = ('officer', 'reviewer')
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
            validate_application(body, model)
            payload = json.dumps(body, sort_keys=True, allow_nan=False)
            owner = user['name']
            old = db.execute('SELECT id,payload FROM applications WHERE owner=? AND request_id=?',
                             (owner, key)).fetchone()
            if old:
                if old['payload'] != payload:
                    raise HTTPException(409, 'Save identifier already used.')
                return {'id': old['id']}
            cursor = db.execute('INSERT INTO applications(owner,request_id,payload) VALUES(?,?,?)',
                                (owner, key, payload))
            log(db, owner, 'Application saved', cursor.lastrowid)
            return {'id': cursor.lastrowid}

    @app.get('/applications')
    def records(request: Request, before: int = 0):
        with connect(path) as db:
            user = identity(db, request)
            rows = db.execute("""SELECT id,owner,created FROM applications
                WHERE (owner=? OR ?='reviewer') AND (?=0 OR id<?) ORDER BY id DESC LIMIT 21""",
                              (user['name'], user['role'], before, before)).fetchall()
            log(db, user['name'], 'Applications listed')
            return [dict(row) for row in rows]

    @app.get('/applications/{record_id}')
    def read(request: Request, record_id: int):
        with connect(path) as db:
            user = identity(db, request)
            row = db.execute("""SELECT payload FROM applications WHERE id=?
                AND (owner=? OR ?='reviewer')""", (record_id, user['name'], user['role'])).fetchone()
            if not row:
                raise HTTPException(404, 'Application unavailable.')
            log(db, user['name'], 'Application opened', record_id)
            return json.loads(row['payload'])

    @app.get('/audit')
    def history(request: Request, before: int = 0):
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
