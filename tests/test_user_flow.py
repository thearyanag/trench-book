"""Account boundaries and durable journey behavior; no provider or cloud calls."""
from copy import deepcopy
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid

from baglore.jobs import IngestionJobs
from baglore.library import FlowError, UserLibrary
from baglore.social import atomic_json
from baglore.storage import allowed
from baglore.ui import Handler, static_path
from baglore.video import VideoExports, snapshot_id


def model():
    return {'id':'wrap-source','profile':{'handle':'@reader','name':'Reader'},
            'period':{'timezone':'UTC','label':'2026'},'editorial':{'status':'curated'},
            'cards':[{'id':'cover'},{'id':'one','amount':'42'},{'id':'summary'}],
            'defaultSelection':['cover','one','summary']}


def preferences():
    return {'cards':['cover','summary'],'amounts':False,'handle':False,'music':True,'motion':False,'timezone':'UTC'}


class Request(Handler):
    def __init__(self,path,body=None,headers=None,cloud=False):
        self.path=path;raw=json.dumps(body).encode() if body is not None else b''
        self.headers={'Host':'127.0.0.1:8766','Origin':'http://127.0.0.1:8766','Content-Type':'application/json',
                      'Content-Length':str(len(raw)),**(headers or {})}
        self.server=SimpleNamespace(server_port=8766,public_origin='https://trenchbook.example' if cloud else None,local_preview=not cloud)
        self.rfile=io.BytesIO(raw);self.wfile=io.BytesIO()
    def send_response(self,code):self.code=code
    def send_header(self,key,value):
        if not hasattr(self,'response_headers'):self.response_headers={}
        self.response_headers[key]=value
    def end_headers(self):pass
    def log_message(self,*args):pass
    def result(self):return json.loads(self.wfile.getvalue())


class LibraryTests(unittest.TestCase):
    def test_frozen_editions_are_idempotent_and_private_to_requester(self):
        with tempfile.TemporaryDirectory() as root:
            library=UserLibrary(root);source=model()
            saved=library.save('user_one',source)
            source['cards'][1]['amount']='100'
            self.assertEqual(library.get('user_one',saved['id'])['cards'][1]['amount'],'42')
            self.assertEqual(library.save('user_one',model())['id'],saved['id'])
            self.assertEqual(len(library.list('user_one')),1)
            self.assertEqual(library.list('user_two'),[])
            with self.assertRaises(KeyError):library.get('user_two',saved['id'])
            self.assertNotEqual(library.save('user_two',model())['id'],saved['id'])

    def test_only_finished_editorial_can_enter_library(self):
        with tempfile.TemporaryDirectory() as root:
            library=UserLibrary(root);source=model();source['editorial']['status']='unavailable'
            with self.assertRaises(FlowError):library.save('user_one',source)
            self.assertEqual(library.list('user_one'),[])

    def test_saved_privacy_and_selection_survive_restart_and_reject_bad_data(self):
        with tempfile.TemporaryDirectory() as root:
            library=UserLibrary(root);saved=library.save('user_one',model())
            library.save_preferences('user_one',saved['id'],preferences())
            self.assertEqual(UserLibrary(root).preferences('user_one',saved['id']),preferences())
            for invalid in ({**preferences(),'handle':'false'},{**preferences(),'cards':['one']},
                            {**preferences(),'timezone':'../private'},{**preferences(),'extra':1}):
                with self.assertRaises(ValueError):library.save_preferences('user_one',saved['id'],invalid)
            self.assertEqual(library.preferences('user_one',saved['id']),preferences())
            (Path(root)/'.cache/library/user_one/preferences'/(saved['id']+'.json')).write_text('invalid')
            with self.assertRaises(FlowError):library.preferences('user_one',saved['id'])

    def test_durable_failure_preserves_previous_library(self):
        with tempfile.TemporaryDirectory() as root:
            library=UserLibrary(root);library.save('user_one',model());before=library.list('user_one')
            source=model();source['cards'][1]['amount']='99'
            with patch('baglore.library.atomic_json',side_effect=RuntimeError('storage offline')):
                with self.assertRaises(RuntimeError):library.save('user_one',source)
            self.assertEqual(library.list('user_one'),before)
            self.assertTrue(allowed('.cache/library/user_one/index.json'))
            self.assertFalse(allowed('.cache/library/../../.env.local'))

    def test_profile_checks_are_bounded_per_account(self):
        with tempfile.TemporaryDirectory() as root:
            library=UserLibrary(root)
            for _ in range(30):library.consume_profile_check('user_one')
            with self.assertRaises(FlowError):library.consume_profile_check('user_one')
            library.consume_profile_check('user_two')


class CreationTests(unittest.TestCase):
    def test_idempotency_active_limit_and_owner_isolation(self):
        with tempfile.TemporaryDirectory() as root:
            manager=IngestionJobs(root,lambda _:model());manager.worker.shutdown(wait=True);manager.worker=Mock()
            one={'fomo':'reader','timezone':'UTC'};key=str(uuid.uuid4())
            job=manager.submit_for('user_one',one,key)
            self.assertEqual(manager.submit_for('user_one',one,key)['id'],job['id'])
            self.assertEqual(manager.submit_for('user_one',one,str(uuid.uuid4()))['id'],job['id'])
            manager.worker.submit.assert_called_once()
            for options,request_key in (({'fomo':'another'},key),({'fomo':'another'},str(uuid.uuid4()))):
                with self.assertRaises(FlowError):manager.submit_for('user_one',options,request_key)
            with self.assertRaises(KeyError):manager.get_for('user_two',job['id'])
            self.assertEqual(manager.list_for('user_two'),[])
            self.assertNotIn('owner',job);self.assertNotIn('requestKey',job)

    def test_daily_and_global_limits_cannot_be_raised_by_client(self):
        with tempfile.TemporaryDirectory() as root:
            manager=IngestionJobs(root,lambda _:model());manager.worker.shutdown(wait=True);manager.worker=Mock()
            for _ in range(3):
                job=manager.submit_for('user_one',{'fomo':'reader'},str(uuid.uuid4()))
                manager._update(job['id'],status='failed')
            with self.assertRaises(FlowError) as denied:manager.submit_for('user_one',{'fomo':'reader'},str(uuid.uuid4()))
            self.assertEqual(denied.exception.code,'daily-limit')
            for i in range(20):manager.submit_for('user_queue'+str(i),{'fomo':'reader'},str(uuid.uuid4()))
            with self.assertRaises(FlowError) as full:manager.submit_for('user_nine',{'fomo':'reader'},str(uuid.uuid4()))
            self.assertEqual(full.exception.code,'queue-full')
            with self.assertRaises(ValueError):manager.submit_for('user_one',{'fomo':'reader','budgets':{'fomo':300}},str(uuid.uuid4()))

    def test_complete_job_saves_edition_and_restart_keeps_inputs(self):
        with tempfile.TemporaryDirectory() as root:
            manager=IngestionJobs(root,lambda _:model());manager.worker.shutdown(wait=True);manager.worker=Mock()
            job=manager.submit_for('user_one',{'fomo':'reader'},str(uuid.uuid4()))
            with patch('baglore.pipeline.generate_wrap',return_value={'wrapId':'wrap-source','wrapUrl':'old'}):
                manager._run_combined(job['id'],{})
            complete=manager.get_for('user_one',job['id'])
            self.assertEqual(complete['status'],'complete');self.assertTrue(complete['wrapId'].startswith('book-'))
            other=manager.submit_for('user_two',{'fomo':'reader'},str(uuid.uuid4()))
            restarted=IngestionJobs(root,lambda _:model())
            try:
                recovered=restarted.get_for('user_two',other['id'])
                self.assertEqual(recovered['status'],'interrupted');self.assertEqual(recovered['inputs'],{'fomo':'reader'})
                self.assertEqual(restarted.get_for('user_one',job['id'])['wrapId'],complete['wrapId'])
            finally:restarted.worker.shutdown(wait=True)


class PersonalApiTests(unittest.TestCase):
    def test_backend_does_not_silently_use_the_seeded_preview_account(self):
        request=Request('/api/me');request.server.local_preview=False
        request.do_GET()
        self.assertEqual(request.code,401)
        self.assertEqual(request.result()['code'],'sign-in-required')

    def test_new_signed_in_account_has_no_preview_editions(self):
        with tempfile.TemporaryDirectory() as root,patch('baglore.ui.LIBRARY',UserLibrary(root)) as library, \
                patch('baglore.ui.JOBS') as jobs,patch('baglore.ui.VIDEOS') as videos:
            library.save('local-preview',model())
            jobs.list_for.return_value=[];videos.list_for.return_value=[]
            request=Request('/api/me',headers={'X-Trenchbook-User':'user_NewReader'})
            request.server.local_preview=False;request.do_GET()
            self.assertEqual(request.code,200)
            self.assertEqual(request.result()['wraps'],[])
            self.assertEqual(request.result()['user'],{'id':'user_NewReader','localPreview':False})
            self.assertEqual(len(library.list('local-preview')),1)

    def test_browser_entry_redirects_to_clerk_gateway_and_marker_is_not_identity(self):
        request=Request('/create?next=story');request.server.local_preview=False
        request.server.local_app_origin='http://localhost:8787';request.do_GET()
        self.assertEqual(request.code,302)
        self.assertEqual(request.response_headers['Location'],'http://localhost:8787/create?next=story')
        request=Request('/api/me',headers={'X-Trenchbook-Gateway':'1'})
        request.server.local_preview=False;request.do_GET()
        self.assertEqual(request.code,401)

    def test_no_auth_configuration_is_only_available_in_explicit_preview_mode(self):
        request=Request('/api/auth/config');request.do_GET()
        self.assertEqual(request.result(),{'provider':'none','localPreview':True})
        request=Request('/api/auth/config');request.server.local_preview=False
        request.server.local_app_origin='http://localhost:8787';request.do_GET()
        self.assertEqual(request.result(),{'provider':'gateway','origin':'http://localhost:8787'})

    def test_creation_is_same_origin_and_closed_by_default_in_cloud(self):
        body={'fomo':'reader','requestKey':str(uuid.uuid4())}
        for change in ({'Origin':None},{'Origin':'https://evil.example'},{'Host':'evil.example'}):
            request=Request('/api/me/jobs',body,change);request.do_POST();self.assertEqual(request.code,403)
        headers={'Origin':'https://trenchbook.example','X-Baglore-Host':'trenchbook.example','X-Trenchbook-User':'user_one'}
        request=Request('/api/me/jobs',body,headers,cloud=True);request.do_POST();self.assertEqual(request.code,403)
        self.assertEqual(request.result()['code'],'creation-closed')
        with patch('baglore.ui.JOBS') as jobs:
            jobs.submit_for.return_value={'id':'job','status':'queued'}
            request=Request('/api/me/jobs',body,{**headers,'X-Trenchbook-Generation':'1'},cloud=True);request.do_POST()
            self.assertEqual(request.code,202);jobs.submit_for.assert_called_once_with('user_one',{'fomo':'reader'},body['requestKey'])

    def test_private_api_requires_verified_identity_and_hides_foreign_edition(self):
        request=Request('/api/me',cloud=True);request.do_GET();self.assertEqual(request.code,401)
        with tempfile.TemporaryDirectory() as root,patch('baglore.ui.LIBRARY',UserLibrary(root)) as library:
            saved=library.save('user_one',model())
            request=Request('/api/me/wraps/'+saved['id'],headers={'X-Trenchbook-User':'user_two'});request.do_GET()
            self.assertEqual(request.code,404)

    def test_spa_routes_do_not_expose_repo_files(self):
        for path in ('/create','/my','/ready/book-abc','/export/image','/watch/book-abc'):
            self.assertEqual(static_path(path).name,'index.html')
        for path in ('/.env.local','/../.env.local','/.cache/library/user_one/index.json'):
            self.assertIsNone(static_path(path))

    def test_preview_policy_allows_authenticated_media_blobs(self):
        request=Request('/api/me');request.reply(200,b'{}')
        self.assertIn("media-src 'self' blob:",request.response_headers['Content-Security-Policy'])

    def test_owned_exports_are_separate_from_other_readers_and_old_jobs(self):
        with tempfile.TemporaryDirectory() as root:
            manager=VideoExports(root,lambda _:model());manager.worker.shutdown(wait=True);manager.worker=Mock()
            source=model();options={'wrap':source['id'],'snapshotId':snapshot_id(source),**preferences()}
            with patch.object(manager,'_revision',return_value='test'):
                job=manager.submit(options,owner='user_one',model_override=source)
                self.assertEqual(manager.submit(options,owner='user_one',model_override=source)['id'],job['id'])
            self.assertEqual(manager.list_for('user_two'),[])
            with self.assertRaises(KeyError):manager.get(job['id'],'user_two',strict=True)
            self.assertNotIn('owner',manager.get(job['id'],'user_one',strict=True))
            manager.jobs[job['id']].pop('owner')
            with self.assertRaises(KeyError):manager.get(job['id'],'user_one',strict=True)
