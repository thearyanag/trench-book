import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from baglore import ui


class ReaderRequest(ui.Handler):
    def __init__(self, path):
        self.path = path
        self.server = SimpleNamespace(server_port=8080)
        self.wfile = io.BytesIO()

    def send_response(self, status): self.status = status
    def send_header(self, *args): pass
    def end_headers(self): pass


def saved_deck(identity, count=9):
    ids = ['cover', *[f'moment-{i}' for i in range(count - 2)], 'summary']
    return {'id': identity, 'profile': {'name': identity, 'handle': '@' + identity},
            'period': {'label': '2026'}, 'cards': [{'id': key, 'kind': key} for key in ids],
            'defaultSelection': ids, 'editorial': {'status': 'curated'}}


class WrapIndexTests(unittest.TestCase):
    def test_unreadable_legacy_wrap_does_not_hide_completed_decks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for identity, count in [('aryan', 9), ('frankdegods', 8)]:
                path = root / '.cache/editorial' / identity / 'completed.json'
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps(saved_deck(identity, count)))
            broken = root / '.cache/wraps/wrap-broken.json'
            broken.parent.mkdir(parents=True)
            broken.write_text(json.dumps({'id': 'wrong-identity'}))
            (broken.parent / 'wrap-good.json').write_text(json.dumps(saved_deck('wrap-good', 10)))
            with patch.object(ui, 'ROOT', root), patch.object(ui, 'WEB', root / 'web'), \
                    patch.object(ui, 'SOCIAL', root / 'outputs/social'), patch.object(ui, 'EXAMPLES', {}):
                request = ReaderRequest('/api/wraps')
                with self.assertLogs(level='ERROR') as logs:
                    request.do_GET()
                self.assertEqual(request.status, 200)
                self.assertEqual([m['id'] for m in json.loads(request.wfile.getvalue())],
                                 ['aryan', 'frankdegods', 'wrap-good'])
                self.assertIn('wrap-broken', '\n'.join(logs.output))
                # Failure isolation must preserve the approved deck, including its recap.
                detail = ReaderRequest('/api/wraps/aryan')
                detail.do_GET()
                self.assertEqual(detail.status, 200)
                model = json.loads(detail.wfile.getvalue())
                self.assertEqual(model['defaultSelection'], saved_deck('aryan')['defaultSelection'])

    def test_all_unreadable_wraps_return_an_error_instead_of_an_empty_success(self):
        with patch.object(ui, 'wrap_ids', return_value=['wrap-broken']), \
                patch.object(ui, 'get_wrap', side_effect=ValueError('invalid saved model')):
            request = ReaderRequest('/api/wraps')
            with self.assertLogs(level='ERROR'):
                request.do_GET()
            self.assertEqual(request.status, 500)
            self.assertEqual(json.loads(request.wfile.getvalue()), {'error': 'Wrap data is unavailable'})

    def test_new_install_with_no_wraps_keeps_an_empty_index(self):
        with patch.object(ui, 'wrap_ids', return_value=[]):
            request = ReaderRequest('/api/wraps')
            request.do_GET()
            self.assertEqual(request.status, 200)
            self.assertEqual(json.loads(request.wfile.getvalue()), [])
