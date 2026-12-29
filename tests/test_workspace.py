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

    def test_identifiers_beyond_sqlite_range_are_rejected(self):
        officer = self.login('range')
        reviewer = self.login('rangereview', 'reviewer')
        huge = str(2**63)
        for client, method, url in [
            (officer, 'get', '/applications/' + huge),
            (officer, 'get', '/applications/' + huge + '/timeline'),
            (officer, 'post', '/applications/' + huge + '/review'),
            (officer, 'get', '/applications?before=' + huge),
            (officer, 'get', '/applications?before=-1'),
            (reviewer, 'get', '/audit?before=' + huge),
        ]:
            with self.subTest(url=url):
                body = {'json': {'action': 'submit', 'version': 0}} if method == 'post' else {}
                self.assertIn(getattr(client, method)(url, **body).status_code, (404, 422))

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

    def revision(self, parent, version=0, payment=405):
        return dict(self.body, instalment=payment, revision={
            'parent': parent, 'version': version, 'reason': 'Corrected monthly payment.'})

    def test_revision_chain_replaces_old_work_without_changing_history(self):
        owner = self.login('one')
        reviewer = self.login('review', 'reviewer')
        first = owner.post('/applications', json=self.body, headers=self.key).json()['id']
        url = f'/applications/{first}'
        submit = {'action': 'submit', 'version': 0}
        owner.post(url + '/review', json=submit)
        clarify = {'action': 'clarify', 'version': 1, 'note': 'Check payment.'}
        history = reviewer.post(url + '/review', json=clarify).json()
        key = {'Idempotency-Key': secrets.token_hex(16)}
        body = self.revision(first, 2)
        second = owner.post('/applications', json=body, headers=key).json()['id']
        self.assertEqual(owner.post('/applications', json=body, headers=key).json(), {'id': second})
        self.assertEqual(owner.get(url).json(), self.body)
        old = reviewer.get(url + '?with_review=true').json()
        self.assertEqual(old['history'], history)
        self.assertEqual(old['revision']['child'], second)
        self.assertEqual(owner.get('/applications?status=Clarification%20requested').json(), [])
        respond = {'action': 'respond', 'version': 2, 'note': 'Rechecked'}
        self.assertEqual(owner.post(url + '/review', json=respond).status_code, 409)
        self.assertEqual(owner.get('/applications?status=Draft').json()[0]['id'], second)
        next_url = f'/applications/{second}'
        record = reviewer.get(next_url + '?with_review=true').json()
        self.assertEqual(record['history'], [])
        self.assertEqual(record['revision'], {'parent': first, 'child': None, 'original': self.body,
                                              'reason': body['revision']['reason']})
        updated = self.revision(second)
        updated['inputs'] = dict(self.inputs, loan_amnt=11200)
        third = owner.post('/applications', json=updated,
                           headers={'Idempotency-Key': secrets.token_hex(16)}).json()['id']
        self.assertEqual(owner.post(next_url + '/review', json=submit).status_code, 409)
        self.assertEqual(owner.post(f'/applications/{third}/review', json=submit).status_code, 200)
        self.assertEqual([r['id'] for r in reviewer.get('/applications?status=Pending').json()], [third])
        rows = reviewer.get('/applications?status=Superseded').json()
        self.assertEqual([(r['id'], r['parent'], r['child']) for r in rows],
                         [(second, first, third), (first, None, second)])
        audit = reviewer.get('/audit').json()
        self.assertEqual(sum(e['action'] == 'Revision created' for e in audit), 2)
        self.assertNotIn(body['revision']['reason'], json.dumps(audit))

    def test_revision_boundaries_and_stale_writes(self):
        owner, other = self.login('one'), self.login('two')
        reviewer = self.login('review', 'reviewer')
        first = owner.post('/applications', json=self.body, headers=self.key).json()['id']
        key = {'Idempotency-Key': secrets.token_hex(16)}

        def save(client, body):
            return client.post('/applications', json=body, headers=key).status_code

        body = self.revision(first)
        self.assertEqual(save(other, body), 404)
        self.assertEqual(save(reviewer, body), 403)
        self.assertEqual(save(owner, self.revision(first, payment=360.0)), 400)
        for bad in [None, {}, {'parent': True}, {'version': False}, {'reason': '  '},
                    {'reason': 'x' * 1001}, {'parent': 2**64}, {'owner': 'two'}]:
            revision = {**body['revision'], **bad} if bad else bad
            self.assertEqual(save(owner, dict(body, revision=revision)), 400)
        self.assertEqual(save(owner, self.revision(first, version=1)), 409)
        self.assertEqual(save(owner, body), 200)
        self.assertEqual(save(owner, dict(self.body, instalment=405)), 409)
        self.assertEqual(save(owner, dict(body, revision=dict(body['revision'], reason='Different'))), 409)
        second = owner.get('/applications?status=Draft').json()[0]['id']
        self.assertEqual(other.get(f'/applications/{second}?with_review=true').status_code, 404)
        self.assertEqual(other.get('/applications?status=Superseded').json(), [])
        key = {'Idempotency-Key': secrets.token_hex(16)}
        url = f'/applications/{second}/review'
        owner.post(url, json={'action': 'submit', 'version': 0})
        self.assertEqual(save(owner, self.revision(second, 1, 500)), 409)
        reviewer.post(url, json={'action': 'clarify', 'version': 1, 'note': 'Check.'})
        self.assertEqual(save(owner, self.revision(second, 0, 500)), 409)
        owner.post(url, json={'action': 'respond', 'version': 2, 'note': 'Checked.'})
        reviewer.post(url, json={'action': 'approve', 'version': 3, 'note': 'Confirmed.'})
        self.assertEqual(save(owner, self.revision(second, 4, 500)), 409)
        self.assertEqual(len(owner.get('/applications').json()), 2)

    def test_revision_atomicity_and_concurrent_saves(self):
        from concurrent.futures import ThreadPoolExecutor
        owner = self.login('one')
        first = owner.post('/applications', json=self.body, headers=self.key).json()['id']
        with connect(self.path) as db:
            db.execute("""CREATE TRIGGER fail_link BEFORE INSERT ON audit
                          WHEN NEW.action='Revision created' BEGIN SELECT RAISE(ABORT,'forced'); END""")

        def revise(payment):
            return owner.post('/applications', json=self.revision(first, payment=payment),
                              headers={'Idempotency-Key': secrets.token_hex(16)}).status_code

        with self.assertRaises(sqlite3.IntegrityError):
            revise(405)
        with connect(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM revisions').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT count(*) FROM applications').fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM audit WHERE action='Application superseded'").fetchone()[0], 0)
            db.execute('DROP TRIGGER fail_link')
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(revise, [405, 410])), [200, 409])
        self.assertEqual(len(owner.get('/applications?status=Draft').json()), 1)
        self.assertEqual(len(owner.get('/applications?status=Superseded').json()), 1)

    def test_workspace_upgrade_retains_pending_reviews(self):
        owner = self.login('one')
        first = owner.post('/applications', json=self.body, headers=self.key).json()['id']
        url = f'/applications/{first}'
        history = owner.post(url + '/review', json={'action': 'submit', 'version': 0}).json()
        with connect(self.path) as db:
            db.execute('DROP VIEW revision_queue')
            db.execute('DROP TABLE revisions')
        self.app = create_app(self.path, self.dashboard)
        restored = self.client()
        restored.cookies.update(owner.cookies)
        restored.headers['X-Workspace'] = owner.headers['X-Workspace']
        self.assertEqual(restored.get('/applications?status=Pending').json()[0]['id'], first)
        self.assertEqual(restored.get(url + '?with_review=true').json()['history'], history)

    def test_case_timeline_from_any_version_with_tied_timestamps(self):
        owner = self.login('officer')
        reviewer = self.login('reviewer', 'reviewer')

        def save(body):
            key = {'Idempotency-Key': secrets.token_hex(16)}
            return owner.post('/applications', headers=key, json=body).json()['id']

        def act(client, record, version, action, note):
            result = client.post(f'/applications/{record}/review',
                                 json={'version': version, 'action': action, 'note': note})
            self.assertEqual(result.status_code, 200)

        first = save(self.body)
        act(owner, first, 0, 'submit', 'Initial application')
        act(reviewer, first, 1, 'clarify', 'Check payment')
        unrelated = save(self.body)
        second = save(self.revision(first, version=2))
        third = save(dict(self.revision(second), inputs=dict(self.inputs, loan_amnt=11000),
                          revision={'parent': second, 'version': 0, 'reason': 'Corrected principal'}))
        act(owner, third, 0, 'submit', 'New amount')
        act(reviewer, third, 1, 'clarify', 'Confirm term')
        act(owner, third, 2, 'respond', '36 months')
        act(reviewer, third, 3, 'approve', 'Reviewed')
        with connect(self.path) as db:
            for table in ('applications', 'review_events'):
                db.execute(f"UPDATE {table} SET created='2026-01-01 00:00:00'")
        timeline = reviewer.get(f'/applications/{second}/timeline').json()
        for record in (first, second, third):
            self.assertEqual(owner.get(f'/applications/{record}/timeline').json(), timeline)
        self.assertEqual([v['id'] for v in timeline], [first, second, third])
        self.assertEqual([v['parent'] for v in timeline], [None, first, second])
        self.assertEqual([v['status'] for v in timeline], ['Superseded', 'Superseded', 'Approved'])
        self.assertEqual([v['changes'] for v in timeline], [[], ['instalment'], ['loan_amnt']])
        self.assertEqual(timeline[1]['reason'], 'Corrected monthly payment.')
        self.assertEqual(timeline[2]['reason'], 'Corrected principal')
        self.assertEqual(timeline[1]['events'], [])
        self.assertEqual(timeline[0]['events'][1]['note'], 'Check payment')
        self.assertEqual([e['action'] for e in timeline[2]['events']],
                         ['Submitted', 'Clarification requested', 'Responded and resubmitted', 'Approved'])
        self.assertEqual(timeline[2]['events'][2]['actor'], 'officer')
        self.assertEqual(timeline[2]['events'][2]['note'], '36 months')
        self.assertEqual(timeline[2]['events'][3]['created'], '2026-01-01 00:00:00')
        self.assertNotIn('11000', json.dumps(timeline))
        self.assertNotIn('inputs', json.dumps(timeline))
        solo = owner.get(f'/applications/{unrelated}/timeline').json()
        self.assertEqual([(v['id'], v['status'], v['events']) for v in solo], [(unrelated, 'Draft', [])])
        audit = reviewer.get('/audit').json()
        self.assertEqual(sum(e['action'] == 'Case timeline opened' for e in audit), 5)
        self.assertNotIn('Corrected principal', json.dumps(audit))
        self.assertNotIn('36 months', json.dumps(audit))

    def test_case_list_has_one_row_per_linked_case(self):
        owner, other = self.login('one'), self.login('two')
        reviewer = self.login('review', 'reviewer')

        def save(client, body):
            key = {'Idempotency-Key': secrets.token_hex(16)}
            return client.post('/applications', headers=key, json=body).json()['id']

        def ids(client, query=''):
            response = client.get('/cases' + query)
            self.assertEqual(response.status_code, 200)
            return [row['id'] for row in response.json()]

        first = save(owner, self.body)
        solo = save(owner, self.body)
        private = save(other, self.body)
        second = save(owner, self.revision(first))
        third = save(owner, self.revision(second, payment=410))
        rows = owner.get('/cases').json()
        self.assertEqual([(r['id'], r['first'], r['versions'], r['status']) for r in rows],
                         [(third, first, 3, 'Draft'), (solo, solo, 1, 'Draft')])
        self.assertNotIn('payload', json.dumps(rows))
        self.assertEqual(ids(reviewer), [third, private, solo])
        # Any version number finds its case. Another officer's number finds nothing.
        for number in (first, second, third):
            self.assertEqual(ids(owner, f'?application={number}'), [third])
        self.assertEqual(ids(other, f'?application={first}'), [])
        self.assertEqual(ids(owner, '?application=9999'), [])
        # Filters describe the newest version only.
        owner.post(f'/applications/{third}/review', json={'action': 'submit', 'version': 0})
        self.assertEqual(ids(reviewer, '?status=Pending'), [third])
        self.assertEqual(ids(owner, '?status=Draft'), [solo])
        self.assertEqual(ids(owner, f'?status=Draft&application={first}'), [])
        self.assertEqual(ids(owner, '?status=Superseded'), [])
        self.assertEqual(self.client().get('/cases').status_code, 401)
        for bad in ('0', '-1', 'x', str(2**63)):
            self.assertEqual(owner.get('/cases?application=' + bad).status_code, 422)
        self.assertEqual(owner.get('/cases?before=' + str(2**63)).status_code, 422)
        self.assertTrue(any(e['action'] == 'Cases listed' for e in reviewer.get('/audit').json()))

    def test_case_list_pages_and_hides_inconsistent_links(self):
        owner, other = self.login('one'), self.login('two')
        reviewer = self.login('review', 'reviewer')
        with connect(self.path) as db:
            for i in range(1, 51):
                db.execute('INSERT INTO applications(id,owner,request_id,payload) VALUES (?,?,?,?)',
                           (i, 'one', str(i), json.dumps(self.body)))
            # Twenty-five cases of two versions each: 1-26, 2-27 and so on.
            db.executemany('INSERT INTO revisions(parent,child,version,reason) VALUES (?,?,0,?)',
                           [(i, i + 25, 'Corrected') for i in range(1, 26)])
        page = owner.get('/cases').json()
        self.assertEqual([r['id'] for r in page], list(range(50, 29, -1)))
        self.assertEqual({r['versions'] for r in page}, {2})
        rest = owner.get(f"/cases?before={page[19]['id']}").json()
        self.assertEqual([r['id'] for r in rest], list(range(30, 25, -1)))
        with connect(self.path) as db:
            db.execute("UPDATE applications SET owner='two' WHERE id=50")
        for client in (owner, other, reviewer):
            self.assertEqual(client.get('/cases?application=50').json(), [])
            self.assertEqual(client.get('/applications/50/timeline').status_code, 404)

    def test_case_timeline_requires_access_to_every_record(self):
        owner, other = self.login('one'), self.login('two')
        first = owner.post('/applications', json=self.body, headers=self.key).json()['id']
        other_id = other.post('/applications', json=self.body, headers=self.key).json()['id']
        url = f'/applications/{first}/timeline'
        self.assertEqual(self.client().get(url).status_code, 401)
        self.assertEqual(other.get(url).status_code, 404)
        self.assertEqual(owner.get('/applications/9999/timeline').status_code, 404)
        self.assertEqual(owner.get(f'/applications/{2**64}/timeline').status_code, 404)
        with connect(self.path) as db:
            db.execute('INSERT INTO revisions(parent,child,version,reason) VALUES (?,?,0,?)',
                       (first, other_id, 'Invalid cross-owner link'))
        self.assertEqual(owner.get(url).status_code, 404)
        self.assertEqual(other.get(f'/applications/{other_id}/timeline').status_code, 404)
        with connect(self.path) as db:
            reads = db.execute("SELECT count(*) FROM audit WHERE action='Case timeline opened'")
            self.assertEqual(reads.fetchone()[0], 0)

    def test_case_timeline_spans_record_pages_and_refreshes(self):
        owner = self.login('one')
        reviewer = self.login('review', 'reviewer')
        first = owner.post('/applications', json=self.body, headers=self.key).json()['id']
        last = first
        for i in range(22):
            last = owner.post('/applications', json=self.revision(last, payment=400+i),
                              headers={'Idempotency-Key': secrets.token_hex(16)}).json()['id']
        url = f'/applications/{first}/timeline'
        self.assertEqual(len(owner.get(url).json()), 23)
        review = f'/applications/{last}/review'
        owner.post(review, json={'action': 'submit', 'version': 0})
        self.assertEqual(reviewer.get(url).json()[-1]['status'], 'Pending')
        reviewer.post(review, json={'action': 'decline', 'version': 1, 'note': 'Reviewed'})
        self.assertEqual(owner.get(url).json()[-1]['status'], 'Declined')
