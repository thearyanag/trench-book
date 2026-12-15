"""Private durable files through a container-only Cloudflare R2 binding gateway.

The gateway is an outbound intercept, not a public HTTP endpoint. Local runs keep
their existing filesystem behavior. Remote writes fail closed before publication.
"""
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener, ProxyHandler

from .concurrency import ordered_map

MAX_FILE = 64 * 1024 * 1024
_store = None


def allowed(key):
    if not isinstance(key, str) or "\\" in key or "\0" in key:
        return False
    parts = PurePosixPath(key).parts
    if not parts or key != "/".join(parts) or any(p in (".", "..") for p in parts):
        return False
    if key in (".cache/credentials/fomo-session.json", ".cache/credentials/pump-request-headers.json"):
        return True
    prefixes = (".cache/wraps/", ".cache/library/", ".cache/generated-sources/", ".cache/editorial/",
                ".cache/ingestion-jobs/", ".cache/pump/", ".cache/fomo/",
                ".cache/coingecko/", ".cache/pump-profiles/", "outputs/social/")
    if key.startswith(prefixes) and key.endswith(".json"):
        return True
    if key.startswith(("web/assets/tokens/", "web/assets/profiles/")):
        return Path(key).suffix.lower() in (".json", ".png", ".jpg", ".webp", ".gif")
    return len(parts) == 4 and parts[:2] == (".cache", "video-exports") and parts[3] in (
        "status.json", "film.mp4", "poster.jpg")


class StorageError(RuntimeError):
    pass


class DurableFiles:
    def __init__(self, root, origin="http://baglore.storage"):
        self.root = Path(root).resolve()
        self.origin = origin.rstrip("/")
        from .ingest import NoRedirect
        self.opener = build_opener(ProxyHandler({}), NoRedirect)
        self.lock = threading.RLock()

    def key(self, path):
        path = Path(path)
        if path.is_symlink():
            raise StorageError("Cannot persist a symlink")
        try:
            key = path.resolve().relative_to(self.root).as_posix()
        except ValueError:
            raise StorageError("File is outside the durable state root") from None
        if not allowed(key):
            raise StorageError("Unsupported durable state path")
        return key

    def request(self, route, method="GET", data=None, missing=False):
        try:
            request = Request(self.origin + route, method=method, data=data)
            with self.opener.open(request, timeout=45) as response:
                result = response.read(MAX_FILE + 1)
                if len(result) > MAX_FILE:
                    raise StorageError("Durable file exceeds its size limit")
                return result
        except HTTPError as error:
            status = error.code
            error.close()
            if missing and status == 404:
                return None
            raise StorageError(f"Durable storage request failed (HTTP {status})") from None
        except (URLError, TimeoutError, OSError):
            raise StorageError("Durable storage is temporarily unavailable") from None

    def put(self, path, contents=None):
        key = self.key(path)
        with self.lock:
            if contents is None:
                if Path(path).stat().st_size > MAX_FILE:
                    raise StorageError("Durable file exceeds its size limit")
                contents = Path(path).read_bytes()
            if len(contents) > MAX_FILE:
                raise StorageError("Durable file exceeds its size limit")
            self.request("/files/" + quote(key, safe="/"), "PUT", contents)

    def get(self, path):
        key = self.key(path)
        with self.lock:
            return self._download(key)

    def _download(self, key):
        path = self.root / key
        data = self.request("/files/" + quote(key, safe="/"), missing=True)
        if data is None:
            return False
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return True

    def restore(self):
        # Only restore runs before serving. Hold the normal read/write lock
        # while up to eight independent, validated paths download per page.
        with self.lock:
            count, cursor = 0, None
            while True:
                query = "?" + urlencode({"cursor": cursor}) if cursor else ""
                page = json.loads(self.request("/files" + query))
                keys = []
                for key in page["keys"]:
                    if not allowed(key) or self.key(self.root / key) != key:
                        raise StorageError("Invalid file in durable state listing")
                    if not key.endswith(("/film.mp4", "/poster.jpg")):
                        keys.append(key)
                count += sum(ordered_map(self._download, keys, workers=8))
                cursor = page.get("cursor")
                if not cursor:
                    return count


def configure(root, origin="http://baglore.storage"):
    global _store
    _store = DurableFiles(root, origin)
    return _store


def persist_file(path, contents=None):
    if _store is not None:
        _store.put(path, contents)


def ensure_file(path):
    if not Path(path).is_file() and _store is not None:
        return _store.get(path)
    return Path(path).is_file()
