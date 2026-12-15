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
from .jobs import IngestionJobs, WRAP_WORKERS, WRAP_CAPACITY
from .video import VIDEO_WORKERS, VideoExports, snapshot_id
from .storage import StorageError
from .library import FlowError, UserLibrary, user_id

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DEMOS = ROOT / "outputs/baglore-ledger-2026-12-05"
PERSONAL = ROOT / "outputs/baglore-aryan-2026-12-05"
SOCIAL = ROOT / "outputs/social"
JOBS = IngestionJobs(ROOT, wrap_loader=lambda identity: get_wrap(identity))
LIBRARY = JOBS.library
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
    from .editorial import Editor, is_publishable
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
    if editorial and not is_publishable(model):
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
    import re
    if re.fullmatch(r'/(?:class(?:/[A-Za-z0-9_]{1,15})?|my|create|sign-in|sign-up|(?:creating|ready|watch|share|export|finale|sample)/[A-Za-z0-9_-]+)?/?', decoded):
        decoded = '/index.html'
    if any(part.startswith(".") or part == ".." for part in decoded.split("/") if part):
        return None
    target = (WEB / (decoded.lstrip("/") or "index.html")).resolve()
    if not target.is_relative_to(WEB.resolve()) or not target.is_file():
        return None
    return target


VIDEOS = VideoExports(ROOT, get_wrap)


class Handler(BaseHTTPRequestHandler):
    def requester(self):
        owner = self.headers.get('X-Trenchbook-User')
        if not owner and getattr(self.server, 'local_preview', False):
            owner = 'local-preview'
        return user_id(owner)

    def creation_enabled(self):
        return getattr(self.server, 'local_preview', False) or self.headers.get('X-Trenchbook-Generation') == '1'

    def personal_get(self, path):
        owner = self.requester()
        if path == '/api/me':
            self.reply(200, json.dumps({'user': {'id': owner, 'localPreview': owner == 'local-preview'},
                'wraps': LIBRARY.list(owner), 'jobs': JOBS.list_for(owner), 'exports': VIDEOS.list_for(owner),
                'limits': {'creationEnabled': self.creation_enabled(), 'dailyStories': 3, 'dailyVideos': 5,
                           'wrapWorkers':WRAP_WORKERS,'unfinishedWrapCapacity':WRAP_CAPACITY}}).encode())
            return
        if path.startswith('/api/me/wraps/'):
            tail = path.removeprefix('/api/me/wraps/').split('/')
            if len(tail)==2 and tail[1]=='preferences':
                result=LIBRARY.preferences(owner,tail[0])
            elif len(tail)==1:
                result=LIBRARY.get(owner,tail[0])
            else:
                raise KeyError(path)
            self.reply(200, json.dumps(result).encode())
            return
        if path.startswith('/api/me/jobs/'):
            self.reply(200, json.dumps(JOBS.get_for(owner, path.removeprefix('/api/me/jobs/'))).encode())
            return
        if path.startswith('/api/me/exports/'):
            parts = path.removeprefix('/api/me/exports/').split('/')
            if len(parts) == 1:
                self.reply(200, json.dumps(VIDEOS.get(parts[0], owner, strict=True)).encode())
            elif len(parts) == 2:
                target, job = VIDEOS.file(parts[0], parts[1], owner, strict=True)
                self.export_file(target, job, parts[1])
            else:
                raise KeyError(path)
            return
        raise KeyError(path)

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
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'self'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            target = static_path(path)
            gateway = getattr(self.server, 'local_app_origin', None)
            if (gateway and not getattr(self.server, 'local_preview', False)
                    and target is not None and target.name == 'index.html'
                    and self.headers.get('X-Trenchbook-Gateway') != '1'):
                self.send_response(302)
                self.send_header('Location', gateway + self.path)
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if path == '/health':
                active = any(j['status'] in ('queued','running','waiting-for-browser') for j in tuple(JOBS.jobs.values()))
                active |= any(j['status'] in ('queued','rendering') for j in tuple(VIDEOS.jobs.values()))
                health={'status':'ready','activeJobs':active,'videoWorkers':VIDEO_WORKERS}
                if os.environ.get('TRENCHBOOK_RELEASE'):health['release']=os.environ['TRENCHBOOK_RELEASE']
                self.reply(200,json.dumps(health).encode())
                return
            if path == '/api/auth/config':
                if getattr(self.server, 'local_preview', False):
                    config={'provider':'none','localPreview':True}
                else:
                    config={'provider':'gateway','origin':gateway or getattr(self.server,'public_origin',None)}
                self.reply(200,json.dumps(config).encode())
                return
            if path == '/api/me' or path.startswith('/api/me/'):
                try:
                    self.personal_get(path)
                except KeyError:
                    self.reply(404, b'{"error":"This saved item could not be found.","code":"not-found"}')
                return
            if path == '/api/yearbook' and getattr(self.server, 'local_preview', False):
                # Production joins published editions with verified X accounts in the Worker.
                self.reply(200,b'{"members":[]}')
                return
            if path == '/api/examples':
                examples=[]
                for identity in ('aryan','frankdegods'):
                    try:
                        model=get_wrap(identity)
                        if model.get('editorial',{}).get('status')=='curated':
                            examples.append({key:model[key] for key in ('id','profile','period')})
                    except (OSError,ValueError,KeyError,RuntimeError):
                        continue
                self.reply(200,json.dumps(examples).encode())
                return
            if path.startswith('/api/exports/'):
                parts=path.strip('/').split('/')
                try:
                    if len(parts)==3:
                        self.reply(200,json.dumps(VIDEOS.get(parts[2], self.requester())).encode())
                    elif len(parts)==4:
                        target,job=VIDEOS.file(parts[2],parts[3], self.requester());self.export_file(target,job,parts[3])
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
        except FlowError as error:
            self.reply(error.status,json.dumps({'error':str(error),'code':error.code}).encode())
        except (OSError, ValueError, KeyError, RuntimeError):
            logging.exception('Failed to serve reader path %s',path)
            self.reply(500, b'{"error":"Wrap data is unavailable"}')

    def do_POST(self):
        route=urlsplit(self.path).path
        combined=False
        import re
        preference_route = re.fullmatch(r'/api/me/wraps/(book-[a-f0-9]{32})/preferences',route)
        personal = route in ('/api/me/jobs','/api/me/exports','/api/me/resolve') or preference_route is not None
        if route not in ("/api/ingestion/jobs",'/api/exports') and not personal:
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
                or ((route=='/api/exports' or personal) and self.headers.get('Origin') not in origins)):
            self.reply(403, b'{"error":"Use a same-origin JSON request"}')
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Invalid job request size")
            options = json.loads(self.rfile.read(length))
            if not isinstance(options, dict):
                raise ValueError("Job options must be an object")
            if personal:
                owner = self.requester()
                if preference_route:
                    result=LIBRARY.save_preferences(owner,preference_route[1],options)
                elif route=='/api/me/resolve':
                    if not self.creation_enabled():
                        raise FlowError('creation-closed','Creation is not open for this beta yet.',403)
                    if set(options)!={'kind','value'}:
                        raise ValueError('Provide one public profile or wallet.')
                    LIBRARY.consume_profile_check(owner)
                    from .profile_preview import preview_profile
                    try:
                        result=preview_profile(ROOT,options['kind'],options['value'])
                    except RuntimeError:
                        raise FlowError('profile-unavailable','This profile could not be checked right now. You can retry.',503) from None
                elif route == '/api/me/jobs':
                    if not self.creation_enabled():
                        raise FlowError('creation-closed','Creation is not open for this beta yet.',403)
                    request_key = options.pop('requestKey', None)
                    result = JOBS.submit_for(owner, options, request_key)
                else:
                    identity = options.get('wrap')
                    if isinstance(identity,str) and identity.startswith('book-'):
                        model = LIBRARY.get(owner, identity)
                    elif identity in ('aryan','frankdegods'):
                        model = get_wrap(identity)
                    else:
                        raise FlowError('not-found','This story could not be found.',404)
                    background=options.pop('background',False)
                    result = VIDEOS.submit(options,owner=owner,model_override=model,background=background)
                self.reply(202,json.dumps(result).encode())
                return
            combined=options.get('platform')=='combined'
            self.reply(202, json.dumps(VIDEOS.submit(options) if route=='/api/exports' else JOBS.submit(options)).encode())
        except FlowError as error:
            self.reply(error.status,json.dumps({'error':str(error),'code':error.code}).encode())
        except KeyError:
            self.reply(404,b'{"error":"This saved item could not be found.","code":"not-found"}')
        except (ValueError, UnicodeError) as error:
            message=str(error) if personal or route=='/api/exports' or combined else 'Invalid profile or collection options'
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
    parser.add_argument('--standalone-preview', action='store_true', help='Explicit unauthenticated developer preview; not the consumer app')
    parser.add_argument('--local-app-origin', default='http://localhost:8787', help='Local Clerk gateway used by browser entry links')
    args = parser.parse_args()
    if args.public_origin:
        origin=urlsplit(args.public_origin)
        if origin.scheme!='https' or not origin.netloc or origin.path or origin.query or origin.fragment or origin.username:
            parser.error('Use one canonical HTTPS public origin')
    local=urlsplit(args.local_app_origin)
    if not args.public_origin and (local.scheme!='http' or local.hostname not in ('localhost','127.0.0.1')
            or local.username or local.password or local.path not in ('','/') or local.query or local.fragment):
        parser.error('Use a loopback HTTP origin for the local Clerk gateway')
    if not args.public_origin and args.host not in ('127.0.0.1','localhost'):
        parser.error('Keep the local backend on loopback; public deployments require the authenticated gateway')
    if args.public_origin and args.standalone_preview:
        parser.error('Standalone preview is only available on loopback')
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.public_origin = args.public_origin
    server.local_preview = args.standalone_preview and not args.public_origin
    server.local_app_origin = None if args.public_origin or server.local_preview else args.local_app_origin.rstrip('/')
    print(f"Trenchbook {'developer preview' if server.local_preview else 'backend'}: http://127.0.0.1:{args.port}", flush=True)
    if server.local_app_origin:print(f"Consumer app with X login: {server.local_app_origin}",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
