"""Renew the enrolled Fomo session through its observed first-party Privy proxy.

Renewal cookies never go to the data API. State is owner-only, and a file lock
serializes rotation across the CLI and local backend worker. No browser fallback.
"""
from contextlib import contextmanager
from email.message import Message
import base64
import fcntl
from http.cookiejar import Cookie, CookieJar
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import time
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError

from .access import AccessRequired, RetryLater, save_credential
from .ingest import NoRedirect
from .social import atomic_json
from .concurrency import path_lock

AUTH_URL = "https://privy.fomo.family/api/v1/sessions"
DATA_URL = "https://prod-api.fomo.family/"
APP_ID = "cm6h485o300n3zj9yl6vpedq7"
COOKIE_NAMES = {"privy-token", "privy-session", "privy-access-token", "privy-refresh-token", "__cf_bm", "cf_clearance", "_cfuvid"}
HEADER_NAMES = {"accept", "authorization", "content-type", "origin", "referer", "privy-app-id", "privy-client", "privy-client-id", "privy-ca-id", "user-agent"}


def token_claims(token):
    try:
        part = token.split(".")[1]
        value = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return value if isinstance(value, dict) else {}
    except (ValueError, IndexError, TypeError, UnicodeError):
        return {}


def access_claims(cookie_header):
    parsed = SimpleCookie()
    try:
        parsed.load(cookie_header)
        return token_claims(parsed["privy-token"].value) if "privy-token" in parsed else {}
    except Exception:
        return {}


def cookie_header(jar, url):
    request = Request(url)
    jar.add_cookie_header(request)
    return request.get_header("Cookie", "")


def cookie_records(jar):
    return [{"name": c.name, "value": c.value, "domain": c.domain, "path": c.path, "secure": c.secure,
             "expires": c.expires, "session": c.discard, "httpOnly": c.has_nonstandard_attr("HttpOnly")} for c in jar]


def cookie_jar(records):
    jar = CookieJar()
    if not isinstance(records, list) or len(records) > 50:
        raise ValueError("Invalid enrolled cookie state")
    for row in records:
        domain = row["domain"]
        plain = domain.lstrip(".")
        if (row["name"] not in COOKIE_NAMES or not (plain == "fomo.family" or plain.endswith(".fomo.family"))
                or not isinstance(row["value"], str) or len(row["value"]) > 32768):
            raise ValueError("Cookie is outside the enrolled Fomo scope")
        expiry = row.get("expires")
        jar.set_cookie(Cookie(0, row["name"], row["value"], None, False, domain, domain.startswith("."), domain.startswith("."),
                              row.get("path", "/"), True, row.get("secure", True), int(expiry) if expiry is not None and expiry > 0 else None,
                              row.get("session", False), None, None, {"HttpOnly": None} if row.get("httpOnly") else {}, False))
    return jar


class FomoSession:
    def __init__(self, env_file, state_file=None):
        self.env_file = Path(env_file)
        self.state_file = Path(state_file) if state_file else self.env_file.parent / ".cache/credentials/fomo-session.json"
        self.renewals = 0

    @property
    def available(self):
        return self.state_file.is_file()

    @contextmanager
    def _locked(self):
        # flock also protects separate processes; this explicit RLock protects
        # concurrent worker threads and platform-specific file-lock semantics.
        with path_lock(self.state_file):
            with self._file_locked():yield

    @contextmanager
    def _file_locked(self):
        self.state_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        lock_file = self.state_file.with_suffix(".lock")
        fd = os.open(lock_file, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _load(self, data_headers):
        if self.state_file.is_symlink() or self.state_file.stat().st_mode & 0o077:
            raise AccessRequired("fomo-direct", "INSECURE_SESSION_STATE", "Fomo renewal state must be an owner-only regular file")
        state = json.loads(self.state_file.read_text())
        if (state.get("url") != AUTH_URL or state.get("headers", {}).get("privy-app-id") != APP_ID
                or not set(state.get("headers", {})).issubset(HEADER_NAMES)
                or not isinstance(state.get("payload"), dict) or set(state["payload"]) - {"refresh_token"}):
            raise AccessRequired("fomo-direct", "INVALID_SESSION_STATE", "The enrolled Fomo renewal contract is invalid")
        jar = cookie_jar(state["cookies"])
        current_subject = access_claims(data_headers.get("Cookie", "")).get("sub")
        if current_subject and current_subject != state.get("subject"):
            raise AccessRequired("fomo-direct", "SESSION_OWNER_MISMATCH", "The configured data cookie belongs to a different enrolled session owner")
        return state, jar

    def _save(self, state, jar):
        state["version"] = 1
        state["cookies"] = [row for row in cookie_records(jar) if row["name"] in COOKIE_NAMES]
        atomic_json(self.state_file, state)
        header = cookie_header(jar, DATA_URL)
        if access_claims(header).get("sub") == state["subject"]:
            save_credential("fomo", "cookie", header, self.env_file, state["headers"].get("user-agent"))

    def _renew(self, state, jar, reserve):
        before = access_claims(cookie_header(jar, DATA_URL))
        headers = dict(state["headers"])
        auth = headers.get("authorization", "").removeprefix("Bearer ")
        if token_claims(auth):
            # The SDK prefers its Privy access token; keep it current after rotation.
            auth_cookies = SimpleCookie()
            auth_cookies.load(cookie_header(jar, AUTH_URL))
            if "privy-access-token" in auth_cookies:
                headers["authorization"] = "Bearer " + auth_cookies["privy-access-token"].value
        request = Request(AUTH_URL, data=json.dumps(state["payload"]).encode(), headers=headers, method="POST")
        jar.add_cookie_header(request)
        reserve()
        try:
            with build_opener(NoRedirect).open(request, timeout=25) as response:
                reply = json.loads(response.read(2_000_001))
                jar.extract_cookies(response, request)
        except HTTPError as error:
            code = error.code
            retry = error.headers.get("Retry-After", "5")
            error.close()
            if code in (429, 503):
                try:
                    delay = max(1, float(retry))
                except ValueError:
                    delay = 5
                raise RetryLater("fomo-session", code, delay) from None
            raise AccessRequired("fomo-direct", "SESSION_RENEWAL_REJECTED", f"Fomo session renewal was rejected (HTTP {code}); a new enrollment is required", code) from None
        except (URLError, TimeoutError, ValueError):
            raise AccessRequired("fomo-direct", "SESSION_RENEWAL_UNAVAILABLE", "Fomo session renewal is temporarily unavailable; published data was preserved") from None
        if not isinstance(reply, dict) or reply.get("session_update_action") == "clear":
            raise AccessRequired("fomo-direct", "SESSION_REVOKED", "Fomo rejected the enrolled session; re-enroll before resuming")
        claims = access_claims(cookie_header(jar, DATA_URL))
        if claims.get("sub") != state["subject"]:
            raise AccessRequired("fomo-direct", "SESSION_OWNER_MISMATCH", "Fomo renewal returned a different account; stored credentials were not replaced")
        if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] <= time.time() + 30:
            raise AccessRequired("fomo-direct", "SESSION_RENEWAL_NO_TOKEN", "Fomo renewal did not issue a usable data-access cookie")
        if isinstance(reply.get("refresh_token"), str):
            state["payload"]["refresh_token"] = reply["refresh_token"]
        self.renewals += 1
        state["lastRenewedAt"] = time.time()
        self._save(state, jar)
        return {"status": "renewed" if claims["exp"] > before.get("exp", 0) else "verified", "ownerMatched": True,
                "sessionAction": reply.get("session_update_action"), "expiresInSeconds": int(claims["exp"] - time.time())}

    @contextmanager
    def context(self, data_headers, reserve):
        if not self.available:
            yield data_headers, None
            return
        with self._locked():
            state, jar = self._load(data_headers)
            claims = access_claims(cookie_header(jar, DATA_URL))
            if claims.get("sub") != state["subject"] or claims.get("exp", 0) <= time.time() + 300:
                self._renew(state, jar, reserve)
            outgoing = {**data_headers, "Cookie": cookie_header(jar, DATA_URL),
                        "User-Agent": state["headers"].get("user-agent", data_headers.get("User-Agent", "Baglore/1.0"))}
            try:
                yield outgoing, jar
            finally:
                self._save(state, jar)

    def renew(self, data_headers, reserve):
        if not self.available:
            raise AccessRequired("fomo-direct", "SESSION_ENROLLMENT_REQUIRED", "No private Fomo renewal state is enrolled")
        with self._locked():
            state, jar = self._load(data_headers)
            return self._renew(state, jar, reserve)

    def enroll(self, bundle, data_headers, reserve):
        """Consume one fresh, permitted SDK exchange and verify it before replacing state."""
        if (not isinstance(bundle, dict) or bundle.get("url") != AUTH_URL
                or bundle.get("headers", {}).get("privy-app-id") != APP_ID
                or not isinstance(bundle.get("payload"), dict) or set(bundle["payload"]) - {"refresh_token"}):
            raise AccessRequired("fomo-direct", "INVALID_SESSION_BOOTSTRAP", "Fomo bootstrap does not match the verified renewal endpoint")
        headers = {k: v for k, v in bundle["headers"].items() if k in HEADER_NAMES and k != "authorization"}
        if any(not isinstance(v, str) or "\r" in v or "\n" in v for v in headers.values()):
            raise ValueError("Invalid renewal header")
        jar = cookie_jar(bundle["cookies"])
        message = Message()
        for line in bundle.get("responseSetCookies", "").split("\n"):
            if line:
                message.add_header("Set-Cookie", line)
        class Incoming:
            def info(self): return message
        jar.extract_cookies(Incoming(), Request(AUTH_URL))
        actual = access_claims(cookie_header(jar, DATA_URL)).get("sub")
        expected = access_claims(data_headers.get("Cookie", "")).get("sub")
        if not actual or not expected or actual != expected:
            raise AccessRequired("fomo-direct", "SESSION_OWNER_MISMATCH", "Fomo bootstrap owner does not match the configured data session")
        payload = dict(bundle["payload"])
        if isinstance(bundle.get("responseAuth", {}).get("refresh_token"), str):
            payload["refresh_token"] = bundle["responseAuth"]["refresh_token"]
        state = {"version": 1, "url": AUTH_URL, "headers": headers, "payload": payload, "subject": actual}
        with self._locked():
            return self._renew(state, jar, reserve)
