import json
import io
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import unquote
import uuid
from types import SimpleNamespace

from baglore import storage
from baglore.jobs import IngestionJobs
from baglore.social import atomic_json
from baglore.video import VideoExports
from baglore.ui import Handler
from baglore.access import credentials, save_credential


class CloudRequest(Handler):
    def __init__(self, headers):
        self.path='/api/ingestion/jobs'
        body=b'{"platform":"fomo","handle":"example"}'
        self.headers={'Host':'container','Content-Type':'application/json','Content-Length':str(len(body)),**headers}
        self.server=SimpleNamespace(server_port=8080,public_origin='https://baglore.example')
        self.rfile=io.BytesIO(body)
        self.wfile=io.BytesIO()
    def send_response(self, status):self.status=status
    def send_header(self,*args):pass
    def end_headers(self):pass


class DurableStorageTests(unittest.TestCase):
    def test_cloud_mutation_requires_canonical_origin_and_overwritten_proxy_host(self):
        for headers in ({}, {'Origin':'https://evil.example','X-Baglore-Host':'baglore.example'},
                        {'Origin':'https://baglore.example'},
                        {'Origin':'https://baglore.example','X-Baglore-Host':'evil.example'}):
            request=CloudRequest(headers)
            request.do_POST()
            self.assertEqual(request.status,403)
        request=CloudRequest({'Origin':'https://baglore.example','X-Baglore-Host':'baglore.example'})
        with patch('baglore.ui.JOBS') as manager:
            manager.submit.return_value={'id':'test','status':'queued'}
            request.do_POST()
            self.assertEqual(request.status,202)

    def test_private_session_and_wrap_restore_with_owner_only_permissions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            files = storage.DurableFiles(root)
            remote = {'.cache/credentials/fomo-session.json': b'{"rotation":2}',
                      '.cache/wraps/wrap-test.json': b'{"id":"wrap-test"}',
                      '.cache/video-exports/test/film.mp4': b'video'}
            def request(route, method='GET', data=None, missing=False):
                if route == '/files':
                    return json.dumps({'keys': list(remote), 'cursor': None}).encode()
                key = unquote(route.removeprefix('/files/'))
                if method == 'PUT':
                    remote[key] = data
                    return b''
                return remote.get(key)
            with patch.object(files, 'request', side_effect=request), patch.object(storage, '_store', files):
                self.assertEqual(files.restore(), 2)
                self.assertEqual((root/'.cache/credentials/fomo-session.json').stat().st_mode & 0o777, 0o600)
                movie = root/'.cache/video-exports/test/film.mp4'
                self.assertFalse(movie.exists())
                self.assertTrue(storage.ensure_file(movie))
                self.assertEqual(movie.read_bytes(), b'video')
                atomic_json(root/'.cache/credentials/fomo-session.json', {'rotation': 3})
                self.assertEqual(json.loads(remote['.cache/credentials/fomo-session.json']), {'rotation': 3})

    def test_restore_overlaps_distinct_keys_and_waits_for_every_page(self):
        with tempfile.TemporaryDirectory() as temp:
            files = storage.DurableFiles(temp)
            first = ['.cache/wraps/a.json', '.cache/wraps/b.json']
            last = '.cache/wraps/c.json'
            barrier = threading.Barrier(2, timeout=3)
            def request(route, **kwargs):
                if route == '/files':
                    return json.dumps({'keys': first, 'cursor': 'more'}).encode()
                if route == '/files?cursor=more':
                    self.assertTrue(all((files.root / key).is_file() for key in first))
                    return json.dumps({'keys': [last]}).encode()
                key = unquote(route.removeprefix('/files/'))
                if key in first:
                    barrier.wait()
                return key.encode()
            with patch.object(files, 'request', side_effect=request):
                self.assertEqual(files.restore(), 3)
            for key in [*first, last]:
                self.assertEqual((files.root / key).read_text(), key)
                self.assertEqual((files.root / key).stat().st_mode & 0o777, 0o600)

    def test_restore_rejects_invalid_page_and_propagates_remote_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            files = storage.DurableFiles(temp)
            page = {'keys': ['.cache/wraps/a.json', '../outside']}
            with patch.object(files, 'request', return_value=json.dumps(page).encode()) as get:
                with self.assertRaises(storage.StorageError):
                    files.restore()
                get.assert_called_once_with('/files')
            page['keys'][1] = '.cache/wraps/b.json'
            def request(route, **kwargs):
                if route == '/files':
                    return json.dumps(page).encode()
                raise storage.StorageError('unavailable')
            with patch.object(files, 'request', side_effect=request):
                with self.assertRaisesRegex(storage.StorageError, 'unavailable'):
                    files.restore()

    def test_storage_failure_does_not_publish_replacement_or_erase_old_state(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)/'.cache/wraps/wrap-test.json'
            atomic_json(target, {'old': True})
            files = storage.DurableFiles(temp)
            with patch.object(storage, '_store', files), patch.object(files, 'request', side_effect=storage.StorageError('unavailable')):
                with self.assertRaises(storage.StorageError):
                    atomic_json(target, {'new': True})
            self.assertEqual(json.loads(target.read_text()), {'old': True})
            self.assertEqual(list(target.parent.glob('.collect-*')), [])

    def test_ingestion_job_id_survives_restart_and_can_be_retried(self):
        with tempfile.TemporaryDirectory() as temp:
            manager = IngestionJobs(temp)
            try:
                with patch.object(manager, '_run'):
                    job = manager.submit({'platform': 'fomo', 'handle': 'example', 'maxRequests': 1})
            finally:
                manager.worker.shutdown(wait=True)
            restarted = IngestionJobs(temp)
            try:
                recovered = restarted.get(job['id'])
                self.assertEqual(recovered['status'], 'interrupted')
                self.assertTrue(recovered['recoverable'])
                with patch.object(restarted, '_run'):
                    retry = restarted.submit({'platform': 'fomo', 'handle': 'example', 'maxRequests': 1})
                self.assertNotEqual(retry['id'], job['id'])
            finally:
                restarted.worker.shutdown(wait=True)

    def test_render_restart_keeps_job_identity_without_serving_partial_video(self):
        with tempfile.TemporaryDirectory() as temp:
            identity = str(uuid.uuid4())
            atomic_json(Path(temp)/'.cache/video-exports'/identity/'status.json',
                        {'id': identity, 'status': 'rendering', 'signature': 'test'})
            manager = VideoExports(temp, lambda _: {})
            try:
                self.assertEqual(manager.get(identity)['status'], 'interrupted')
                with self.assertRaises(KeyError):
                    manager.file(identity, 'video')
            finally:
                manager.worker.shutdown(wait=True)

    def test_file_boundaries_reject_escape_and_unrelated_private_files(self):
        for key in ('.env.local', '../.env.local', '/.env.local', '.cache/../.env.local',
                    '.cache//wraps/a.json', '.git/config', '.ssh/id_rsa',
                    'web/assets/.env.local', '.cache/credentials/other.json',
                    '.cache/video-exports/a/render.log', 'web/app.js'):
            with self.subTest(key=key):
                self.assertFalse(storage.allowed(key))
        with tempfile.TemporaryDirectory() as temp:
            files = storage.DurableFiles(temp)
            with self.assertRaises(storage.StorageError):
                files.key(Path(temp).parent/'outside.json')

    def test_cloud_session_refresh_updates_process_env_without_writing_static_secrets(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {'BAGLORE_SECRET_ENV':'1'}, clear=True):
            path=Path(temp)/'.env.local'
            save_credential('fomo','cookie','privy-token=renewed',path,'test-agent')
            self.assertFalse(path.exists())
            self.assertEqual(credentials('fomo',path)['Cookie'],'privy-token=renewed')
            self.assertEqual(os.environ['FOMO_USER_AGENT'],'test-agent')


if __name__ == '__main__':
    unittest.main()
