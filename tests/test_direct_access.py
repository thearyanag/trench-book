import base64
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from baglore.access import AccessRequired, RetryLater, credentials, require_access, save_credential
from baglore.ingest import FetchError
from baglore.social import SocialClient

PUMP_KEY = "pf_live_" + "A" * 49  # Synthetic fixture, never sent to a real service.
UID = "00000000-0000-0000-0000-000000000001"


class Response:
    def __init__(self, body):
        self.raw = json.dumps(body).encode()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size):
        return self.raw[:size]


class Opener:
    def __init__(self, responses):
        self.responses, self.requests = iter(responses), []
    def open(self, request, timeout):
        self.requests.append(request)
        value = next(self.responses)
        if isinstance(value, Exception):
            raise value
        return Response(value)


def rejection(status, retry=None):
    return HTTPError("https://provider.invalid/", status, "upstream refusal",
                     {"Retry-After": retry} if retry else {}, io.BytesIO(b"private-upstream-diagnostic"))


class DirectAccessTests(unittest.TestCase):
    def test_official_pump_key_goes_only_to_server_api_without_origin_or_cookie(self):
        with tempfile.TemporaryDirectory() as cache:
            client = SocialClient("pump", cache, headers={"Authorization": "Bearer " + PUMP_KEY})
            client.opener = Opener([{"userId": UID}])
            client.get("/users/" + UID)
            request = client.opener.requests[0]
            self.assertEqual(request.full_url, "https://api.pump.fun/v1/users/" + UID)
            self.assertEqual(request.get_header("Authorization"), "Bearer " + PUMP_KEY)
            self.assertIsNone(request.get_header("Cookie"))
            self.assertIsNone(request.get_header("Origin"))
            self.assertEqual(client.requests, 1)
            self.assertNotIn(PUMP_KEY, "".join(p.read_text() for p in Path(cache).glob("*.json")))

    def test_pump_cookie_uses_web_api_directly_without_browser_transport(self):
        with tempfile.TemporaryDirectory() as cache:
            client = SocialClient("pump", cache, headers={"Cookie": "session=fixture"})
            client.opener = Opener([{"userId": UID}])
            client.get("/users/" + UID)
            self.assertEqual(client.provider, "pump-web")
            self.assertIsNone(client.transport)
            request = client.opener.requests[0]
            self.assertTrue(request.full_url.startswith("https://frontend-api-v3.pump.fun/"))
            self.assertEqual(request.get_header("Cookie"), "session=fixture")

    def test_fomo_cookie_is_sent_directly_with_explicit_chain_scope(self):
        with tempfile.TemporaryDirectory() as cache:
            client = SocialClient("fomo", cache, headers={"Cookie": "session=fixture"})
            client.opener = Opener([{"success": True, "statusCode": 200, "responseObject": {}}])
            client.get("/v2/users/userHandle/test")
            request = client.opener.requests[0]
            self.assertEqual(request.get_header("Cookie"), "session=fixture")
            self.assertIn("56", request.get_header("X-supported-chains"))
            self.assertIsNone(client.transport)

    def test_cookie_or_user_token_cannot_be_sent_to_official_pump_api(self):
        for headers in [{"Cookie": "private-cookie"}, {"Authorization": "Bearer user-jwt"},
                        {"Authorization": "Bearer " + PUMP_KEY, "Cookie": "private-cookie"}]:
            with self.assertRaises(AccessRequired):
                require_access("pump", headers, "pump-official")

    def test_missing_credentials_stop_before_any_network_request(self):
        with tempfile.TemporaryDirectory() as cache:
            for platform, path in [("pump", "/users/" + UID), ("fomo", "/v2/users/userHandle/test")]:
                client = SocialClient(platform, cache)
                client.opener = Opener([])
                with self.assertRaises(AccessRequired):
                    client.get(path)
                self.assertEqual(client.requests, 0)
                self.assertEqual(client.opener.requests, [])

    def test_expired_session_is_detected_without_faking_a_refresh(self):
        payload = base64.urlsafe_b64encode(json.dumps({"exp": 1}).encode()).decode().rstrip("=")
        with self.assertRaises(AccessRequired) as error:
            require_access("fomo", {"Authorization": "Bearer head." + payload + ".signature"})
        self.assertEqual(error.exception.code, "ACCESS_TOKEN_EXPIRED")

    def test_unauthorized_requests_do_not_retry_fall_back_or_replace_cache(self):
        with tempfile.TemporaryDirectory() as cache:
            client = SocialClient("fomo", cache, headers={"Cookie": "secret-fixture-cookie"})
            client.opener = Opener([rejection(401)])
            with self.assertRaises(AccessRequired) as error:
                client.get("/v2/users/userHandle/test")
            self.assertEqual(client.requests, 1)
            self.assertNotIn("private-upstream-diagnostic", json.dumps(error.exception.public()))
            self.assertNotIn("secret-fixture-cookie", json.dumps(error.exception.public()))
            self.assertFalse(list(Path(cache).glob("*.json")))

    def test_retry_after_is_honored_and_every_attempt_counts_against_budget(self):
        with tempfile.TemporaryDirectory() as cache, patch("baglore.social.time.sleep") as sleep:
            client = SocialClient("pump", cache, max_requests=2, headers={"Authorization": "Bearer " + PUMP_KEY})
            client.opener = Opener([rejection(429, "2"), {"userId": UID}])
            self.assertEqual(client.get("/users/" + UID)["userId"], UID)
            self.assertEqual(client.requests, 2)
            self.assertIn(2.0, [c.args[0] for c in sleep.call_args_list])

    def test_long_cooldown_returns_actionable_state_without_sleeping_for_hours(self):
        with tempfile.TemporaryDirectory() as cache, patch("baglore.social.time.sleep") as sleep:
            client = SocialClient("pump", cache, headers={"Authorization": "Bearer " + PUMP_KEY})
            client.opener = Opener([rejection(429, "3600")])
            with self.assertRaises(RetryLater) as error:
                client.get("/users/" + UID)
            self.assertEqual(error.exception.retry_after, 3600)
            sleep.assert_not_called()

    def test_retry_cannot_exceed_request_budget(self):
        with tempfile.TemporaryDirectory() as cache, patch("baglore.social.time.sleep"):
            client = SocialClient("pump", cache, max_requests=1, headers={"Authorization": "Bearer " + PUMP_KEY})
            client.opener = Opener([rejection(503, "1")])
            with self.assertRaises(FetchError):
                client.get("/users/" + UID)
            self.assertEqual(client.requests, 1)

    def test_browser_snapshots_cannot_masquerade_as_direct_authenticated_reads(self):
        with tempfile.TemporaryDirectory() as cache:
            browser = SocialClient("pump", cache, transport=lambda _: {"userId": UID})
            browser.get("/users/" + UID)
            direct = SocialClient("pump", cache, max_requests=0, headers={"Cookie": "session=fixture"})
            with self.assertRaises(FetchError):
                direct.get("/users/" + UID)
            self.assertEqual(direct.hits, 0)

    def test_credential_setup_is_private_preserves_other_keys_and_replaces_stale_mode(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            path = Path(folder) / ".env.local"
            path.write_text("COINGECKO_API_KEY=preserved\nFOMO_ACCESS_TOKEN=old\n")
            save_credential("fomo", "cookie", "session=new", path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertIn("COINGECKO_API_KEY=preserved", path.read_text())
            self.assertNotIn("FOMO_ACCESS_TOKEN", path.read_text())
            self.assertEqual(credentials("fomo", path), {"Cookie": "session=new"})


if __name__ == "__main__":
    unittest.main()
