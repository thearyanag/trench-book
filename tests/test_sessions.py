from email.message import Message
import base64
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import time
import unittest
from unittest.mock import patch

from baglore.access import AccessRequired, credentials, save_credential
from baglore.fomo_session import FomoSession, APP_ID, AUTH_URL
from baglore.social import SocialClient, atomic_json
from baglore.pump_http import request as pump_request


def jwt(subject, expiry):
    payload = base64.urlsafe_b64encode(json.dumps({"sub": subject, "exp": expiry}).encode()).decode().rstrip("=")
    return "fixture." + payload + ".signature"


class SessionResponse:
    def __init__(self, token, action="set"):
        self.headers = Message()
        self.headers.add_header("Set-Cookie", "privy-token=" + token + "; Domain=.fomo.family; Path=/; Secure; HttpOnly; Max-Age=3600")
        self.headers.add_header("Set-Cookie", "privy-refresh-token=new-refresh; Domain=.privy.fomo.family; Path=/; Secure; HttpOnly; Max-Age=86400")
        self.body = json.dumps({"session_update_action": action, "refresh_token": "fixture-marker"}).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, size): return self.body[:size]
    def info(self): return self.headers


class SessionOpener:
    def __init__(self, response): self.response, self.requests = response, []
    def open(self, request, timeout):
        self.requests.append(request)
        return self.response


class FomoSessionTests(unittest.TestCase):
    def enroll(self, root):
        env = Path(root) / ".env.local"
        old = jwt("did:privy:fixture", time.time() + 60)
        env.write_text("COINGECKO_API_KEY=preserved\n")
        save_credential("fomo", "cookie", "privy-token=" + old, env)
        state = {"url": AUTH_URL, "headers": {"privy-app-id": APP_ID, "content-type": "application/json", "user-agent": "fixture-agent"},
                 "payload": {"refresh_token": "fixture-marker"}, "subject": "did:privy:fixture", "cookies": [
                     {"name": "privy-token", "value": old, "domain": ".fomo.family", "path": "/", "secure": True, "expires": time.time() + 60},
                     {"name": "privy-refresh-token", "value": "private-refresh-fixture", "domain": ".privy.fomo.family", "path": "/", "secure": True, "expires": time.time() + 86400}]}
        manager = FomoSession(env)
        atomic_json(manager.state_file, state)
        return env, manager

    def test_near_expiry_renews_and_scopes_refresh_cookie_to_auth_host(self):
        with tempfile.TemporaryDirectory() as root:
            env, manager = self.enroll(root)
            opener = SessionOpener(SessionResponse(jwt("did:privy:fixture", time.time() + 3600)))
            reserved = []
            with patch("baglore.fomo_session.build_opener", return_value=opener):
                with manager.context(credentials("fomo", env), lambda: reserved.append(1)) as (headers, jar):
                    self.assertNotIn("private-refresh-fixture", headers["Cookie"])
                    self.assertIn("privy-token=", headers["Cookie"])
            self.assertEqual(reserved, [1])
            self.assertEqual(manager.renewals, 1)
            self.assertEqual(opener.requests[0].full_url, AUTH_URL)
            self.assertIn("private-refresh-fixture", opener.requests[0].get_header("Cookie"))
            self.assertEqual(manager.state_file.stat().st_mode & 0o777, 0o600)
            self.assertEqual(env.stat().st_mode & 0o777, 0o600)
            self.assertIn("COINGECKO_API_KEY=preserved", env.read_text())
            self.assertEqual(json.loads(manager.state_file.read_text())["payload"]["refresh_token"], "fixture-marker")

    def test_healthy_session_makes_no_renewal_request(self):
        with tempfile.TemporaryDirectory() as root:
            env, manager = self.enroll(root)
            state = json.loads(manager.state_file.read_text())
            state["cookies"][0].update(value=jwt("did:privy:fixture", time.time() + 3600), expires=time.time() + 3600)
            atomic_json(manager.state_file, state)
            with patch("baglore.fomo_session.build_opener") as network:
                with manager.context(credentials("fomo", env), lambda: self.fail("Unexpected renewal")):
                    pass
            network.assert_not_called()

    def test_foreign_renewal_owner_cannot_replace_credentials(self):
        with tempfile.TemporaryDirectory() as root:
            env, manager = self.enroll(root)
            before = env.read_bytes(), manager.state_file.read_bytes()
            opener = SessionOpener(SessionResponse(jwt("did:privy:different", time.time() + 3600)))
            with patch("baglore.fomo_session.build_opener", return_value=opener), self.assertRaises(AccessRequired):
                manager.renew(credentials("fomo", env), lambda: None)
            self.assertEqual(before, (env.read_bytes(), manager.state_file.read_bytes()))

    def test_wrong_enrolled_owner_and_insecure_state_stop_before_network(self):
        with tempfile.TemporaryDirectory() as root:
            env, manager = self.enroll(root)
            with self.assertRaises(AccessRequired):
                manager.renew({"Cookie": "privy-token=" + jwt("other-owner", time.time() + 3600)}, lambda: self.fail("Unexpected request"))
            manager.state_file.chmod(0o644)
            with self.assertRaises(AccessRequired):
                manager.renew(credentials("fomo", env), lambda: self.fail("Unexpected request"))

    def test_auth_domain_and_cookie_domain_cannot_be_changed_to_exfiltrate(self):
        with tempfile.TemporaryDirectory() as root:
            env, manager = self.enroll(root)
            state = json.loads(manager.state_file.read_text())
            state["url"] = "https://example.com/api/v1/sessions"
            atomic_json(manager.state_file, state)
            with self.assertRaises(AccessRequired):
                manager.renew(credentials("fomo", env), lambda: self.fail("Unexpected request"))

    def test_revoked_session_keeps_last_valid_credentials(self):
        with tempfile.TemporaryDirectory() as root:
            env, manager = self.enroll(root)
            before = env.read_bytes(), manager.state_file.read_bytes()
            opener = SessionOpener(SessionResponse(jwt("did:privy:fixture", time.time() + 3600), action="clear"))
            with patch("baglore.fomo_session.build_opener", return_value=opener), self.assertRaises(AccessRequired):
                manager.renew(credentials("fomo", env), lambda: None)
            self.assertEqual(before, (env.read_bytes(), manager.state_file.read_bytes()))

    def test_fresh_enrollment_requires_live_verification_and_omits_captured_bearer(self):
        with tempfile.TemporaryDirectory() as root:
            env, manager = self.enroll(root)
            bundle = json.loads(manager.state_file.read_text())
            bundle["headers"]["authorization"] = "Bearer unnecessary-fixture"
            opener = SessionOpener(SessionResponse(jwt("did:privy:fixture", time.time() + 3600)))
            reserved = []
            with patch("baglore.fomo_session.build_opener", return_value=opener):
                result = manager.enroll(bundle, credentials("fomo", env), lambda: reserved.append(1))
            self.assertTrue(result["ownerMatched"])
            self.assertEqual(reserved, [1])
            self.assertFalse(opener.requests[0].has_header("Authorization"))
            self.assertNotIn("authorization", json.loads(manager.state_file.read_text())["headers"])
            self.assertEqual(manager.state_file.stat().st_mode & 0o777, 0o600)

    def test_foreign_bootstrap_stops_before_network_or_replacing_state(self):
        with tempfile.TemporaryDirectory() as root:
            env, manager = self.enroll(root)
            before = env.read_bytes(), manager.state_file.read_bytes()
            bundle = json.loads(manager.state_file.read_text())
            bundle["cookies"][0]["value"] = jwt("did:privy:other", time.time() + 3600)
            with patch("baglore.fomo_session.build_opener") as network, self.assertRaises(AccessRequired):
                manager.enroll(bundle, credentials("fomo", env), lambda: self.fail("Unexpected request"))
            network.assert_not_called()
            self.assertEqual(before, (env.read_bytes(), manager.state_file.read_bytes()))


class PumpHttp2Tests(unittest.TestCase):
    def test_secret_headers_use_stdin_and_redirects_and_user_curlrc_are_disabled(self):
        output = SimpleNamespace(returncode=0, stdout=b'{"ok":true}\nBAGLORE_HTTP_STATUS:200', stderr=b"")
        with tempfile.TemporaryDirectory() as root, patch("baglore.pump_http.subprocess.run", return_value=output) as run:
            body = pump_request("https://frontend-api-v3.pump.fun/users/example", {"Cookie": "secret-fixture", "Sec-Fetch-Mode": "navigate"}, root)
            argv = run.call_args.args[0]
            self.assertEqual(argv[:2], ["curl", "--disable"])
            self.assertIn("--http2", argv)
            self.assertNotIn("secret-fixture", " ".join(argv))
            self.assertIn(b"secret-fixture", run.call_args.kwargs["input"])
            self.assertNotIn("--location", argv)
            self.assertEqual(body, b'{"ok":true}')
            self.assertFalse(list(Path(root).glob("*.headers")))

    def test_credentials_cannot_be_forwarded_to_other_hosts_or_injected_config_lines(self):
        with tempfile.TemporaryDirectory() as root, patch("baglore.pump_http.subprocess.run") as run:
            with self.assertRaises(ValueError):
                pump_request("https://example.com/", {"Cookie": "private"}, root)
            with self.assertRaises(ValueError):
                pump_request("https://frontend-api-v3.pump.fun/users/example", {"Cookie": "bad\noutput=other"}, root)
            run.assert_not_called()

    def test_accepted_header_profile_selects_http2_and_keeps_values_and_order(self):
        with tempfile.TemporaryDirectory() as root:
            env = Path(root) / ".env.local"
            save_credential("pump", "cookie", "auth_token=fixture", env)
            atomic_json(Path(root) / ".cache/credentials/pump-request-headers.json", {
                "headers": {"accept": "text/html", "sec-fetch-mode": "navigate", "user-agent": "fixture-agent"},
                "headerOrder": ["accept", "cookie", "sec-fetch-mode", "user-agent"]})
            h = credentials("pump", env)
            self.assertEqual(list(h)[:4], ["Accept", "Cookie", "Sec-Fetch-Mode", "User-Agent"])
            self.assertEqual(h["Accept"], "text/html")
            self.assertEqual(SocialClient("pump", root, headers=h).http_engine, "curl-http2")
