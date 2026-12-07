"""Local card UI. Serves only web assets and filtered, public-facing view models."""
import argparse
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import mimetypes
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .viewmodels import build_wrap
from .personal import attach_profiles, attach_backend_profiles
from .artwork import bind_token_logos, bind_profile_pictures
from .fomo_wrap import build_fomo_wrap
from .social import HANDLE
from .jobs import IngestionJobs
from .video import VideoExports, snapshot_id
from .storage import StorageError

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DEMOS = ROOT / "outputs/baglore-ledger-2026-12-05"
PERSONAL = ROOT / "outputs/baglore-aryan-2026-12-05"
SOCIAL = ROOT / "outputs/social"
JOBS = IngestionJobs(ROOT)
EXAMPLES = {
    "aryan": ("aryan", PERSONAL / "pump-analysis.json", PERSONAL / "pump-enriched.json"),
    "lxdroper": ("Lxdroper", DEMOS / "lxdroper-analysis.json", DEMOS / "lxdroper-enriched.json"),
    "cupsey": ("cupsey", DEMOS / "cupsey-august-analysis.json", DEMOS / "cupsey-august-dataset.json"),
}


@lru_cache(maxsize=8)
def read_json(path, modified):
    return json.loads(Path(path).read_text())


def load(path):
    return read_json(str(path), path.stat().st_mtime_ns)


def get_wrap(slug, editorial=True):
    from .editorial import Editor
    # Serve the last successful deck as a snapshot. Candidate cache keys include
    # rendered copy, so a later design edit must not expand a completed wrap.
    completed = Editor(ROOT).completed(slug) if editorial else None
    generated=ROOT/'.cache/wraps'/(slug+'.json') if HANDLE.fullmatch(slug) and slug.startswith('wrap-') else None
    if completed is not None:
        model=completed
    elif generated and generated.is_file():
        model=load(generated)
        if model.get('id')!=slug:raise ValueError('Generated snapshot identity mismatch')
    elif slug in EXAMPLES:
        name, report, dataset = EXAMPLES[slug]
        extra = report.parent / "ui-metadata.json"
        model = build_wrap(load(report), load(dataset), slug, name, load(extra) if extra.exists() else {})
        if slug == "aryan":
            pump_source, fomo_source = PERSONAL / "pump-backend-source.json", PERSONAL / "fomo-backend-source.json"
            if pump_source.is_file() and fomo_source.is_file():
                model = attach_backend_profiles(model, load(PERSONAL / "profiles.json"), load(pump_source), load(fomo_source))
            else:
                model = attach_profiles(model, load(PERSONAL / "profiles.json"))
    else:
        if not HANDLE.fullmatch(slug):
            raise KeyError(slug)
        source = load(SOCIAL / "fomo" / (slug + ".json"))
        if source.get("profile", {}).get("userHandle") != slug:
            raise ValueError("Collected source handle does not match")
        model = build_fomo_wrap(source, include_candidates=True)
    if editorial and model.get('editorial', {}).get('status') != 'curated':
        model = Editor(ROOT).cached(model)
    manifest = WEB / "assets/tokens/manifest.json"
    if manifest.exists():
        bind_token_logos(model, load(manifest), manifest.parent)
    portraits = WEB / "assets/profiles/manifest.json"
    if portraits.exists():
        bind_profile_pictures(model, load(portraits), portraits.parent)
    model['snapshotId']=snapshot_id(model)
    return model


def wrap_ids():
    collected = []
    for path in sorted((SOCIAL / "fomo").glob("*.json")):
        if HANDLE.fullmatch(path.stem) and path.stem not in EXAMPLES:
            collected.append(path.stem)
    generated=[p.stem for p in sorted((ROOT/'.cache/wraps').glob('wrap-*.json')) if HANDLE.fullmatch(p.stem)]
    examples=[slug for slug,(_,report,data) in EXAMPLES.items() if report.is_file() and data.is_file()
              and (slug!='aryan' or (PERSONAL/'profiles.json').is_file())]
    completed=[p.parent.name for p in sorted((ROOT/'.cache/editorial').glob('*/completed.json')) if HANDLE.fullmatch(p.parent.name)]
    return list(dict.fromkeys(completed + examples + collected + generated))


def list_wraps():
    identities = wrap_ids()
    records = []
    for identity in identities:
        try:
            model = get_wrap(identity)
            records.append({key: model[key] for key in ('id', 'profile', 'period')})
        except (OSError, ValueError, KeyError, RuntimeError):
            # A broken historical snapshot must not hide the completed decks.
            logging.exception('Saved wrap %s is unavailable for the index', identity)
    if identities and not records:
        raise RuntimeError('No saved wraps are currently readable')
    return records


def static_path(path):
    decoded = unquote(path)
    if any(part.startswith(".") or part == ".." for part in decoded.split("/") if part):
        return None
    target = (WEB / (decoded.lstrip("/") or "index.html")).resolve()
    if not target.is_relative_to(WEB.resolve()) or not target.is_file():
        return None
    return target


VIDEOS = VideoExports(ROOT, get_wrap)


class Handler(BaseHTTPRequestHandler):
    def export_file(self, path, job, kind):
        size=path.stat().st_size;start,end=0,size-1;partial=False
        header=self.headers.get('Range')
        if header:
            import re
            match=re.fullmatch(r'bytes=(\d{0,16})-(\d{0,16})',header)
            if match and any(match.groups()):
                a,b=match.groups()
                if a:
                    start=int(a);end=min(size-1,int(b)) if b else size-1
                else:
                    start=max(0,size-int(b))
                partial=True
            else:
                start=size
            if start>end or start>=size:
                self.send_response(416);self.send_header('Content-Range',f'bytes */{size}');self.end_headers();return
        self.send_response(206 if partial else 200)
        self.send_header('Content-Type','image/jpeg' if kind=='poster' else 'video/mp4')
        self.send_header('Content-Length',str(end-start+1));self.send_header('Accept-Ranges','bytes')
        self.send_header('Cache-Control','private, no-store');self.send_header('X-Content-Type-Options','nosniff')
        if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        if kind=='download':self.send_header('Content-Disposition',f'attachment; filename="{job["filename"]}"')
        self.end_headers()
        try:
            with path.open('rb') as stream:
                stream.seek(start);remaining=end-start+1
                while remaining:
                    chunk=stream.read(min(65536,remaining))
                    if not chunk:break
                    self.wfile.write(chunk);remaining-=len(chunk)
        except (BrokenPipeError,ConnectionResetError):
            pass

    def reply(self, status, body, kind="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'self'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == '/health':
                active = any(j['status'] in ('queued','running','waiting-for-browser') for j in tuple(JOBS.jobs.values()))
                active |= any(j['status'] in ('queued','rendering') for j in tuple(VIDEOS.jobs.values()))
                self.reply(200,json.dumps({'status':'ready','activeJobs':active}).encode())
                return
            if path == '/api/auth/config':
                # Standalone loopback reader. The Cloudflare gateway owns auth.
                self.reply(200,b'{"provider":"none"}')
                return
            if path.startswith('/api/exports/'):
                parts=path.strip('/').split('/')
                try:
                    if len(parts)==3:
                        self.reply(200,json.dumps(VIDEOS.get(parts[2])).encode())
                    elif len(parts)==4:
                        target,job=VIDEOS.file(parts[2],parts[3]);self.export_file(target,job,parts[3])
                    else:raise KeyError(path)
                except KeyError:
                    self.reply(404,b'{"error":"Video export not found"}')
                return
            if path.startswith("/api/ingestion/jobs/"):
                identity = path.removeprefix("/api/ingestion/jobs/")
                try:
                    self.reply(200, json.dumps(JOBS.get(identity)).encode())
                except KeyError:
                    self.reply(404, b'{"error":"Job not found"}')
                return
            if path == "/api/wraps":
                self.reply(200, json.dumps(list_wraps()).encode())
                return
            if path.startswith("/api/wraps/"):
                slug = path.removeprefix("/api/wraps/")
                if slug not in wrap_ids():
                    self.reply(404, b'{"error":"Wrap not found"}')
                else:
                    self.reply(200, json.dumps(get_wrap(slug)).encode())
                return
            target = static_path(path)
            if target is None:
                self.reply(404, b'{"error":"Not found"}')
                return
            self.reply(200, target.read_bytes(), mimetypes.guess_type(target.name)[0] or "application/octet-stream")
        except (OSError, ValueError, KeyError, RuntimeError):
            logging.exception('Failed to serve reader path %s',path)
            self.reply(500, b'{"error":"Wrap data is unavailable"}')

    def do_POST(self):
        route=urlsplit(self.path).path
        combined=False
        if route not in ("/api/ingestion/jobs",'/api/exports'):
            self.reply(404, b'{"error":"Not found"}')
            return
        origins = {f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"}
        public_origin = getattr(self.server, 'public_origin', None)
        if public_origin:
            origins = {public_origin}
        host = self.headers.get("Host")
        if public_origin:
            # Only the private container port receives this overwritten proxy header.
            host = self.headers.get('X-Baglore-Host')
        if (host not in {urlsplit(o).netloc for o in origins} or self.headers.get("Origin", next(iter(origins))) not in origins
                or (public_origin and self.headers.get('Origin') not in origins)
                or self.headers.get("Content-Type", "").split(";")[0] != "application/json"
                or (route=='/api/exports' and self.headers.get('Origin') not in origins)):
            self.reply(403, b'{"error":"Use a same-origin JSON request"}')
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Invalid job request size")
            options = json.loads(self.rfile.read(length))
            if not isinstance(options, dict):
                raise ValueError("Job options must be an object")
            combined=options.get('platform')=='combined'
            self.reply(202, json.dumps(VIDEOS.submit(options) if route=='/api/exports' else JOBS.submit(options)).encode())
        except (ValueError, UnicodeError) as error:
            message=str(error) if route=='/api/exports' or combined else 'Invalid profile or collection options'
            self.reply(400,json.dumps({'error':message}).encode())
        except StorageError:
            self.reply(503,b'{"error":"Storage is temporarily unavailable. Please retry later."}')
        except RuntimeError as error:
            message=str(error) if route=='/api/exports' else 'Another collector is running'
            self.reply(409,json.dumps({'error':message}).encode())

    def log_message(self, fmt, *args):
        if args and str(args[1:2]) != "('200',)":
            super().log_message(fmt, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--host", default='127.0.0.1')
    parser.add_argument("--public-origin", default=os.environ.get('BAGLORE_PUBLIC_ORIGIN'))
    args = parser.parse_args()
    if args.public_origin:
        origin=urlsplit(args.public_origin)
        if origin.scheme!='https' or not origin.netloc or origin.path or origin.query or origin.fragment or origin.username:
            parser.error('Use one canonical HTTPS public origin')
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.public_origin = args.public_origin
    print(f"Trenchbook card UI: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
