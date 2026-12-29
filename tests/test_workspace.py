"""Exercise the local HTTP boundary with temporary accounts and synthetic inputs."""
import importlib.util
import json
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
import unittest

from credit_risk.cohort import FEATURES, CATEGORIES

AVAILABLE = all(importlib.util.find_spec(name) for name in ('fastapi', 'httpx', 'uvicorn'))
if AVAILABLE:
    from fastapi.testclient import TestClient
    from app.workspace import COOKIE, connect, create_app, create_user


@unittest.skipUnless(AVAILABLE, 'Install app/requirements.txt and httpx for workspace tests')
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'records.sqlite'
        model = {'fields': [k for k in FEATURES if k not in CATEGORIES],
                 'categories': {k: ['example'] for k in CATEGORIES}}
        self.dashboard = 'const data = ' + json.dumps({'scoring': model}) + ';/*WORKSPACE*/'
        self.app = create_app(self.path, self.dashboard)
        self.password = secrets.token_hex(16)
        self.inputs = {k: 'example' if k in CATEGORIES else 1 for k in FEATURES}
        self.inputs.update(loan_amnt=10000, fico_midpoint=692, annual_inc=60000)
        self.body = {'inputs': self.inputs, 'instalment': 360}
        self.key = {'Idempotency-Key': secrets.token_hex(16)}

    def client(self):
        client = TestClient(self.app, base_url='http://127.0.0.1:8765')
        self.addCleanup(client.close)
        return client

    def login(self, name, role='officer'):
        create_user(self.path, name, role, self.password)
        client = self.client()
        response = client.post('/login', json={'name': name, 'password': self.password},
                               headers={'X-Workspace': 'login'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('httponly', response.headers['set-cookie'].lower())
        page = client.get('/')
        self.assertEqual(page.headers['cache-control'], 'no-store')
        account = json.loads(re.search(r'const account = (.*?);', page.text)[1])
        client.headers['X-Workspace'] = account['nonce']
        return client

    def test_officer_isolation_and_reviewer_read_access(self):
        owner = self.login('one')
        other = self.login('two')
        reviewer = self.login('review', 'reviewer')
        saved = owner.post('/applications', json=self.body, headers=self.key).json()
        url = '/applications/' + str(saved['id'])
        self.assertEqual(owner.get(url).json(), self.body)
        self.assertEqual(other.get('/applications').json(), [])
        self.assertEqual(other.get(url).status_code, 404)
        self.assertEqual(owner.get('/audit').status_code, 403)
        self.assertEqual(reviewer.get(url).json(), self.body)
        self.assertEqual(reviewer.post('/applications', json=self.body, headers=self.key).status_code, 403)
        events = reviewer.get('/audit').json()
        self.assertTrue(any(e['action'] == 'Application opened' and e['actor'] == 'review' for e in events))
        self.assertNotIn('annual_inc', json.dumps(events))

    def test_session_expiry_and_logout(self):
        client = self.client()
        self.assertNotIn('const account', client.get('/').text)
        self.assertEqual(client.get('/applications').status_code, 401)
        self.assertEqual(client.post('/login', headers={'X-Workspace': 'login'},
                                     json={'name': 'unknown', 'password': 'invalid'}).status_code, 401)
        self.assertNotIn(COOKIE, client.cookies)
        user = self.login('one')
        self.assertEqual(user.get('/applications', headers={'X-Workspace': 'stale'}).status_code, 401)
        self.assertEqual(user.post('/logout', headers={'Origin': 'http://example.org'}).status_code, 403)
        token = user.cookies[COOKIE]
        self.assertEqual(user.post('/logout').status_code, 200)
        user.cookies.set(COOKIE, token)
        self.assertEqual(user.get('/applications').status_code, 401)
        expired = self.login('two')
        with connect(self.path) as db:
            db.execute('UPDATE sessions SET expires=0')
        self.assertEqual(expired.get('/applications').status_code, 401)

    def test_idempotent_save_and_restart(self):
        user = self.login('one')
        saved = user.post('/applications', json=self.body, headers=self.key).json()
        self.assertEqual(user.post('/applications', json=self.body, headers=self.key).json(), saved)
        changed = dict(self.body, instalment=450)
        self.assertEqual(user.post('/applications', json=changed, headers=self.key).status_code, 409)
        self.app = create_app(self.path, self.dashboard)
        recovered = self.client()
        recovered.cookies.update(user.cookies)
        recovered.headers['X-Workspace'] = user.headers['X-Workspace']
        self.assertEqual(len(recovered.get('/applications').json()), 1)
        with connect(self.path) as db:
            count = db.execute("SELECT count(*) FROM audit WHERE action='Application saved'").fetchone()[0]
            self.assertEqual(count, 1)

    def test_reject_invalid_inputs_and_roll_back_failed_audit(self):
        user = self.login('one')
        for update in [{'loan_status': 'Charged Off'}, {'loan_amnt': -2}, {'fico_midpoint': 1000},
                       {'open_acc': 3}, {'dti': True}, {'purpose': 'unseen'}, {'annual_inc': 12.345}]:
            data = dict(self.body, inputs={**self.inputs, **update})
            self.assertEqual(user.post('/applications', json=data, headers=self.key).status_code, 400)
        with connect(self.path) as db:
            db.execute("""CREATE TRIGGER fail_log BEFORE INSERT ON audit
                          WHEN NEW.action='Application saved' BEGIN SELECT RAISE(ABORT,'forced'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            user.post('/applications', json=self.body, headers=self.key)
        self.assertEqual(user.get('/applications').json(), [])

    def test_review_permissions_history_and_retry(self):
        owner = self.login('one')
        other = self.login('two')
        reviewer = self.login('review', 'reviewer')
        record = owner.post('/applications', json=self.body, headers=self.key).json()['id']
        url = f'/applications/{record}'
        endpoint = url + '/review'
        submit = {'action': 'submit', 'version': 0}
        approve = {'action': 'approve', 'version': 0, 'note': 'Checked the terms.'}
        self.assertEqual(reviewer.post(endpoint, json=approve).status_code, 409)
        self.assertEqual(reviewer.post(endpoint, json=submit).status_code, 403)
        self.assertEqual(other.post(endpoint, json=submit).status_code, 404)
        self.assertEqual(owner.post(endpoint, json=submit).status_code, 200)
        self.assertEqual(len(owner.post(endpoint, json=submit).json()), 1)
        self.assertEqual(other.get('/applications?status=Pending').json(), [])
        self.assertEqual(reviewer.get('/applications?status=Pending').json()[0]['id'], record)
        approve['version'] = 1
        self.assertEqual(owner.post(endpoint, json=approve).status_code, 403)
        self.assertEqual(reviewer.post(endpoint, json=dict(approve, note=' ')).status_code, 400)
        clarify = {'action': 'clarify', 'version': 1, 'note': 'Confirm the loan term.'}
        self.assertEqual(reviewer.post(endpoint, json=clarify).status_code, 200)
        self.assertEqual(reviewer.get('/applications?status=Pending').json(), [])
        respond = {'action': 'respond', 'version': 2, 'note': 'Confirmed 36 months.'}
        self.assertEqual(owner.post(endpoint, json=respond).status_code, 200)
        self.assertEqual(reviewer.post(endpoint, json=approve).status_code, 409)
        approve['version'] = 3
        self.assertEqual(reviewer.post(endpoint, json=approve).status_code, 200)
        self.assertEqual(reviewer.post(endpoint, json=dict(approve, action='decline', version=4)).status_code, 409)
        self.assertEqual(other.get(url + '?with_review=true').status_code, 404)
        history = owner.get(url + '?with_review=true').json()['history']
        self.assertEqual([e['status'] for e in history],
                         ['Pending', 'Clarification requested', 'Pending', 'Approved'])
        self.assertEqual(history[1]['note'], clarify['note'])
        self.assertEqual(owner.get(url).json(), self.body)
        actions = reviewer.get('/audit').json()
        self.assertEqual(sum(e['action'] == 'Application approved' for e in actions), 1)
        self.assertNotIn(clarify['note'], json.dumps(actions))

    def test_concurrent_reviewers_and_audit_failure(self):
        from concurrent.futures import ThreadPoolExecutor
        owner = self.login('officer')
        reviewers = [self.login(name, 'reviewer') for name in ('alpha', 'beta')]
        saved = owner.post('/applications', json=self.body, headers=self.key).json()
        url = f"/applications/{saved['id']}/review"
        with connect(self.path) as db:
            db.execute("""CREATE TRIGGER fail_review BEFORE INSERT ON audit
                          WHEN NEW.action='Application submitted' BEGIN SELECT RAISE(ABORT,'forced'); END""")
        submit = {'action': 'submit', 'version': 0}
        with self.assertRaises(sqlite3.IntegrityError):
            owner.post(url, json=submit)
        with connect(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM review_events').fetchone()[0], 0)
            db.execute('DROP TRIGGER fail_review')
        owner.post(url, json=submit)

        def decide(index):
            body = {'version': 1, 'action': ['approve', 'decline'][index], 'note': 'Test decision'}
            return reviewers[index].post(url, json=body).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(decide, [0, 1])), [200, 409])
        with connect(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM review_events').fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT count(*) FROM audit WHERE action IN "
                                        "('Application approved','Application declined')").fetchone()[0], 1)

    def test_existing_records_start_as_drafts(self):
        owner = self.login('one')
        record = owner.post('/applications', json=self.body, headers=self.key).json()
        with connect(self.path) as db:
            db.execute('DROP VIEW application_queue')
            db.execute('DROP TABLE review_events')
        self.app = create_app(self.path, self.dashboard)
        restored = self.client()
        restored.cookies.update(owner.cookies)
        restored.headers['X-Workspace'] = owner.headers['X-Workspace']
        self.assertEqual(restored.get('/applications').json()[0]['status'], 'Draft')
        self.assertEqual(restored.get(f"/applications/{record['id']}").json(), self.body)
