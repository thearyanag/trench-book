"""Private, immutable editions associated with the account that requested them."""
from copy import deepcopy
from contextlib import contextmanager
import fcntl
import hashlib
import json
from pathlib import Path
import re
import threading

from .social import atomic_json, now
from .video import snapshot_id

USER = re.compile(r'(?:user_[A-Za-z0-9]+|local-preview)\Z')
BOOK = re.compile(r'book-[a-f0-9]{32}\Z')


class FlowError(RuntimeError):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.status = code, status


def user_id(value):
    if not isinstance(value, str) or not USER.fullmatch(value):
        raise FlowError('sign-in-required', 'Sign in to continue.', 401)
    return value


class UserLibrary:
    def __init__(self, root):
        self.folder = Path(root) / '.cache/library'
        self.lock = threading.RLock()

    def _folder(self, owner):
        return self.folder / user_id(owner)

    @contextmanager
    def _write_lock(self, owner):
        # The server and a bounded operator recovery can save for the same owner.
        folder = self._folder(owner)
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (folder / '.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def _index(self, owner):
        path = self._folder(owner) / 'index.json'
        if not path.is_file():
            return {'version': 1, 'wraps': []}
        try:
            index = json.loads(path.read_text())
            if not isinstance(index, dict) or index.get('version') != 1 or not isinstance(index.get('wraps'), list):
                raise ValueError('Invalid library')
            if any(not BOOK.fullmatch(row['id']) for row in index['wraps']):
                raise ValueError('Invalid edition')
            return index
        except (OSError, ValueError, KeyError, TypeError):
            raise FlowError('library-unavailable', 'Your saved editions could not load. Please retry.', 503) from None

    def list(self, owner):
        with self.lock:
            return deepcopy(self._index(owner)['wraps'])

    def save(self, owner, model):
        owner = user_id(owner)
        from .editorial import is_publishable
        if not is_publishable(model):
            raise FlowError('editing-unavailable', 'We could not finish choosing your chapters. Please retry.', 503)
        selection = model.get('defaultSelection', [])
        ids = [card['id'] for card in model.get('cards', [])]
        if (not 2 <= len(selection) <= 36 or len(set(ids)) != len(ids)
                or len(set(selection)) != len(selection) or not {'cover', 'summary'} <= set(selection)
                or not set(selection) <= set(ids)):
            raise FlowError('invalid-edition', 'This story could not be saved. Please retry.', 503)
        identity = 'book-' + hashlib.sha256((owner + ':' + snapshot_id(model)).encode()).hexdigest()[:32]
        frozen = deepcopy(model)
        frozen['sourceWrapId'] = frozen['id']
        frozen['id'] = identity
        frozen['snapshotId'] = snapshot_id(frozen)
        with self.lock, self._write_lock(owner):
            index = self._index(owner)
            existing = next((r for r in index['wraps'] if r['id'] == identity), None)
            if not existing:
                atomic_json(self._folder(owner) / 'wraps' / (identity + '.json'), frozen)
                row = {'id': identity, 'profile': frozen['profile'], 'period': frozen['period'],
                       'chapters': len(selection), 'createdAt': now(), 'snapshotId': frozen['snapshotId']}
                index['wraps'].insert(0, row)
                atomic_json(self._folder(owner) / 'index.json', index)
        return self.get(owner, identity)

    def get(self, owner, identity):
        if not isinstance(identity, str) or not BOOK.fullmatch(identity):
            raise KeyError(identity)
        path = self._folder(owner) / 'wraps' / (identity + '.json')
        if not path.is_file():
            raise KeyError(identity)
        model = json.loads(path.read_text())
        if model.get('id') != identity or model.get('snapshotId') != snapshot_id(model):
            raise FlowError('library-unavailable', 'This saved edition could not load. Please retry.', 503)
        return model

    def preferences(self, owner, identity):
        model = self.get(owner, identity)
        path = self._folder(owner) / 'preferences' / (identity + '.json')
        defaults = {'cards': model['defaultSelection'], 'amounts': True, 'handle': True,
                    'music': True, 'motion': True, 'timezone': model['period'].get('timezone', 'UTC')}
        if not path.is_file():
            return defaults
        try:
            settings = json.loads(path.read_text())
            self._validate_preferences(model, settings)
            return settings
        except (OSError, ValueError, TypeError, KeyError):
            raise FlowError('preferences-unavailable', 'Your sharing choices could not load. Please retry.', 503) from None

    @staticmethod
    def _validate_preferences(model, settings):
        from .video import validate_options
        if not isinstance(settings, dict) or set(settings) != {'cards', 'amounts', 'handle', 'music', 'motion', 'timezone'}:
            raise ValueError('Choose supported sharing settings.')
        validate_options({'wrap': model['id'], 'snapshotId': snapshot_id(model), **settings}, model)

    def save_preferences(self, owner, identity, settings):
        model = self.get(owner, identity)
        self._validate_preferences(model, settings)
        with self.lock:
            atomic_json(self._folder(owner) / 'preferences' / (identity + '.json'), settings)
        return settings

    def consume_profile_check(self, owner):
        with self.lock:
            path = self._folder(owner) / 'profile-checks.json'
            record = json.loads(path.read_text()) if path.is_file() else {}
            if record.get('date') != now()[:10]:
                record = {'date': now()[:10], 'count': 0}
            if record['count'] >= 30:
                raise FlowError('profile-check-limit', 'You have checked several profiles today. Please try again later.', 429)
            record['count'] += 1
            atomic_json(path, record)
