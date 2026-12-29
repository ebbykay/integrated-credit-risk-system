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
