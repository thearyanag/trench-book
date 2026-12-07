"""Loopback-only, credential-free operator bridge for authenticated public JSON reads."""
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import threading
from urllib.parse import parse_qs, urlsplit

from .ingest import FetchError
from .social import ORIGINS, validate_path


class BrowserTransport:
    def __init__(self, port=8767, timeout=600):
        self.port, self.timeout = port, timeout
        self.origin = f"http://127.0.0.1:{port}"
        self.nonce = secrets.token_urlsafe(32)
        self.pending = None
        self.condition = threading.Condition()
        self.finished = False
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def reply(self, status, body):
                body = body.encode()
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path != "/" or self.headers.get("Host") != f"127.0.0.1:{owner.port}":
                    self.reply(404, "Not found")
                    return
                with owner.condition:
                    job = owner.pending
                    content = '<h1>Collection complete</h1>' if owner.finished else '<h1>Waiting for the next API read</h1><meta http-equiv="refresh" content="1">'
                    if job and not job["done"]:
                        content = (f'<h1>Public JSON collection</h1><p>Read {job["id"]}</p><a id="source" href="{html.escape(job["url"])}" target="_blank" rel="noreferrer">Open source JSON</a>'
                                   f'<p>{html.escape(job["url"])}</p><form method="post" action="/response"><input type="hidden" name="nonce" value="{owner.nonce}">'
                                   f'<input type="hidden" name="id" value="{job["id"]}"><label>Public API response<textarea name="response" rows="12" cols="80" required></textarea></label>'
                                   '<button type="submit">Store response and continue</button></form>')
                self.reply(200, '<!doctype html><meta charset="utf-8"><title>Trenchbook collector</title><style>body{font:16px system-ui;max-width:900px;margin:40px auto;padding:24px}textarea{display:block;max-width:100%;margin:20px 0}button{padding:12px}</style>' + content)

            def do_POST(self):
                if (self.path != "/response" or self.headers.get("Origin") != owner.origin
                        or self.headers.get("Host") != f"127.0.0.1:{owner.port}"):
                    self.reply(403, "Invalid local request origin")
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 24_000_000:
                        raise ValueError()
                    fields = parse_qs(self.rfile.read(length).decode(), strict_parsing=True, max_num_fields=4)
                    if not secrets.compare_digest(fields["nonce"][0], owner.nonce):
                        raise ValueError()
                    body = json.loads(fields["response"][0], parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
                    with owner.condition:
                        job = owner.pending
                        if not job or job["done"] or str(job["id"]) != fields["id"][0]:
                            raise ValueError()
                        job["body"], job["done"] = body, True
                        owner.condition.notify_all()
                    self.send_response(303)
                    self.send_header("Location", "/")
                    self.end_headers()
                except (ValueError, KeyError, UnicodeError):
                    self.reply(400, "Invalid JSON response or stale request")

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.sequence = 0

    def __call__(self, url):
        parsed = urlsplit(url)
        platform = next((name for name, origin in ORIGINS.items() if f"{parsed.scheme}://{parsed.netloc}" == origin), None)
        validate_path(platform, parsed.path)
        with self.condition:
            self.sequence += 1
            job = {"id": self.sequence, "url": url, "done": False}
            self.pending = job
            if not self.condition.wait_for(lambda: job["done"], timeout=self.timeout):
                self.pending = None
                raise FetchError("Browser-assisted collection timed out; completed API pages remain cached")
            self.pending = None
            return job["body"]

    def close(self):
        self.finished = True
        self.server.shutdown()
        self.server.server_close()
