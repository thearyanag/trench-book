"""One-use loopback form for a permitted session bootstrap; never logs credentials."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import sys
import threading
import json
from http.cookies import SimpleCookie
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from baglore.access import save_credential
from baglore.social import atomic_json

PORT = 8768
ORIGIN = f"http://127.0.0.1:{PORT}"
NONCE = secrets.token_urlsafe(32)
RENEWAL = "--fomo-renewal" in sys.argv
PUMP_HEADERS = "--pump-headers" in sys.argv
PROVIDERS = ["fomo"] if RENEWAL else ["pump"] if PUMP_HEADERS else ["fomo", "pump"]
completed = []
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        raw = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != "/" or self.headers.get("Host") != f"127.0.0.1:{PORT}":
            self.reply(404, "Not found")
            return
        with lock:
            if len(completed) == len(PROVIDERS):
                self.reply(200, "<h1>Session import complete</h1><p>Credentials were stored locally with mode 0600. This temporary receiver is closing.</p>")
                return
            platform = PROVIDERS[len(completed)]
        self.reply(200, f'<!doctype html><meta charset="utf-8"><title>Baglore session bootstrap</title><h1>Import {platform} session</h1>'
                   '<p>Local one-use receiver. Values are never returned or logged.</p><form method="post" action="/save">'
                   f'<input type="hidden" name="nonce" value="{NONCE}"><input type="hidden" name="platform" value="{platform}">'
                   '<label>Session credential<input type="password" name="credential" autocomplete="off" required maxlength="131072"></label>'
                   '<label>Session user agent<input type="text" name="user_agent" autocomplete="off" maxlength="1024"></label>'
                   '<button type="submit">Save locally</button></form>')

    def do_POST(self):
        if self.path != "/save" or self.headers.get("Host") != f"127.0.0.1:{PORT}" or self.headers.get("Origin") != ORIGIN:
            self.reply(403, "Invalid local origin")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 200000:
                raise ValueError()
            fields = parse_qs(self.rfile.read(length).decode(), strict_parsing=True, max_num_fields=4)
            if not secrets.compare_digest(fields["nonce"][0], NONCE):
                raise ValueError()
            with lock:
                if len(completed) >= len(PROVIDERS) or fields["platform"][0] != PROVIDERS[len(completed)]:
                    raise ValueError()
                platform = fields["platform"][0]
                if PUMP_HEADERS:
                    from urllib.parse import urlsplit
                    from baglore.social import validate_path
                    bundle = json.loads(fields["credential"][0])
                    parsed = urlsplit(bundle.get("url", ""))
                    if (parsed.scheme != "https" or parsed.netloc != "frontend-api-v3.pump.fun"
                            or bundle.get("browserStatus") != 200 or not isinstance(bundle.get("headers"), dict)
                            or any(k.startswith(":") or not isinstance(v, str) or "\r" in v or "\n" in v for k, v in bundle["headers"].items())):
                        raise ValueError()
                    validate_path("pump", parsed.path)
                    header_values = {k.lower(): v for k, v in bundle["headers"].items()}
                    cookie = SimpleCookie()
                    cookie.load(header_values.get("cookie", ""))
                    if "auth_token" not in cookie:
                        raise ValueError()
                    bundle["headerOrder"] = list(header_values)
                    bundle["headers"] = {k: v for k, v in header_values.items() if k not in ["cookie", "authorization"]}
                    bundle.update(cookieSource="PUMP_COOKIE", httpVersion="2", validatedCookieNames=["auth_token"])
                    save_credential("pump", "cookie", "auth_token=" + cookie["auth_token"].value, ROOT / ".env.local", header_values.get("user-agent"))
                    atomic_json(ROOT / ".cache/credentials/pump-request-headers.json", bundle)
                elif RENEWAL:
                    bundle = json.loads(fields["credential"][0])
                    if (bundle.get("url") != "https://privy.fomo.family/api/v1/sessions"
                            or bundle.get("headers", {}).get("privy-app-id") != "cm6h485o300n3zj9yl6vpedq7"):
                        raise ValueError()
                    atomic_json(ROOT / ".cache/credentials/fomo-renewal-bootstrap.json", bundle)
                else:
                    save_credential(platform, "cookie", fields["credential"][0], ROOT / ".env.local", fields.get("user_agent", [""])[0])
                completed.append(platform)
                print(platform + " session saved; value redacted", flush=True)
                if len(completed) == len(PROVIDERS):
                    threading.Timer(2, self.server.shutdown).start()
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
        except (ValueError, KeyError, UnicodeError):
            self.reply(400, "Invalid or stale session import")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print("One-use session receiver: " + ORIGIN, flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
