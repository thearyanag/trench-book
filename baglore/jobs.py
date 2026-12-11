"""Bounded local ingestion jobs. Only successful, validated snapshots publish."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import hashlib
import logging
import threading
import uuid
import time

from .social import SOCIAL_GATES, SocialClient, collect_fomo, collect_pump, atomic_json, credentials, HANDLE, UUID, now
from .ingest import FetchError
from .access import AccessRequired, RetryLater
from .library import FlowError, UserLibrary, user_id

WRAP_WORKERS=4
WRAP_CAPACITY=20


class IngestionJobs:
    def __init__(self, root, wrap_loader=None, *, env_file=None):
        self.root = Path(root)
        self.jobs = {}
        self.lock = threading.Lock()
        self.max_workers=WRAP_WORKERS
        self.capacity=WRAP_CAPACITY
        self.env_file=env_file
        self.worker = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="baglore-collector")
        self.wrap_loader = wrap_loader
        self.library = UserLibrary(root)
        self.folder = self.root / '.cache/ingestion-jobs'
        for path in self.folder.glob('*.json'):
            try:
                job = json.loads(path.read_text())
                if str(uuid.UUID(job['id'])) != path.stem:
                    continue
                if job['status'] in ('queued', 'running', 'waiting-for-browser'):
                    job.update(status='interrupted', completedAt=now(), recoverable=True,
                               error='The worker restarted. Retry to resume from the saved source cache.')
                    atomic_json(path, job)
                self.jobs[job['id']] = job
            except (ValueError, KeyError, OSError):
                continue

    def submit_for(self, owner, inputs, request_key):
        """Bounded, account-scoped creation; operator submission stays separate."""
        from .pipeline import generation_options
        owner = user_id(owner)
        if not isinstance(inputs, dict) or set(inputs) - {'wallet', 'pump', 'fomo', 'timezone'}:
            raise ValueError('Provide public profiles or a Solana wallet.')
        try:
            if str(uuid.UUID(request_key)) != request_key:
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise ValueError('Provide a valid request identifier.') from None
        if not self.wrap_loader:
            raise FlowError('creation-unavailable', 'Creation is temporarily unavailable.', 503)
        normalized = generation_options({'platform': 'combined', **inputs,
                                         'refresh': owner != 'local-preview', 'editorial': True})
        signature = hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()
        with self.lock:
            own = [j for j in self.jobs.values() if j.get('owner') == owner]
            prior = next((j for j in own if j.get('requestKey') == request_key), None)
            if prior:
                if prior.get('inputSignature') != signature:
                    raise FlowError('request-conflict', 'This request has different profile inputs.', 409)
                return self._personal(prior)
            active = [j for j in own if j['status'] in ('queued', 'running', 'waiting-for-browser')]
            if active:
                if active[0].get('inputSignature') == signature:
                    return self._personal(active[0])
                raise FlowError('already-creating', 'Your other story is still being prepared.', 409)
            if sum(j.get('createdAt', '').startswith(now()[:10]) for j in own) >= 3:
                raise FlowError('daily-limit', 'You have created three stories today. Please try again tomorrow.', 429)
            if sum(j['status'] in ('queued', 'running', 'waiting-for-browser') for j in self.jobs.values()) >= self.capacity:
                raise FlowError('queue-full', 'A few stories are ahead of you. Please try again shortly.', 429)
            identity = str(uuid.uuid4())
            self._add({'id': identity, 'platform': 'combined', 'owner': owner, 'requestKey': request_key,
                       'inputSignature': signature, 'inputs': dict(inputs), 'status': 'queued', 'phase': 'queued',
                       'progress': 0, 'createdAt': now()})
        self.worker.submit(self._run_combined, identity, normalized)
        return self.get_for(owner, identity)

    def _personal(self, job):
        result = {k: v for k, v in job.items() if k not in ('owner', 'access', 'inputSignature', 'requestKey')}
        if job['status'] == 'queued':
            result['ahead'] = sum(j['id'] != job['id'] and j['status'] in ('queued', 'running', 'waiting-for-browser')
                                  and j['createdAt'] <= job['createdAt'] for j in self.jobs.values())
        return result

    def get_for(self, owner, identity):
        with self.lock:
            job = self.jobs.get(identity)
            if not job or job.get('owner') != user_id(owner):
                raise KeyError(identity)
            job = self._recovered(job)
            return self._personal(job)

    def _recovered(self, job):
        """Adopt a completed operator replay without restarting running collectors."""
        if job['status'] not in ('failed', 'insufficient-data', 'interrupted'):
            return job
        try:
            saved = json.loads((self.folder / (job['id'] + '.json')).read_text())
            if not isinstance(saved, dict) or not isinstance(saved.get('recovery'), dict): return job
            if (saved.get('id') != job['id'] or saved.get('owner') != job.get('owner')
                    or saved.get('status') != 'complete' or saved.get('inputs') != job.get('inputs')
                    or saved.get('recovery', {}).get('mode') != 'saved-data-editorial-only'):
                return job
            self.library.get(job['owner'], saved['wrapId'])
            self.jobs[job['id']] = saved
            return saved
        except (OSError, ValueError, KeyError, TypeError, FlowError):
            return job

    def list_for(self, owner):
        owner = user_id(owner)
        with self.lock:
            return [self._personal(self._recovered(j)) for j in sorted(self.jobs.values(), key=lambda j: j['createdAt'], reverse=True)
                    if j.get('owner') == owner][:30]

    def _add(self, job):
        atomic_json(self.folder / (job['id'] + '.json'), job)
        self.jobs[job['id']] = job

    def submit(self, options):
        if not isinstance(options,dict):raise ValueError('Job options must be an object')
        if options.get('platform')=='combined':
            from .pipeline import generation_options
            normalized=generation_options(options)
            with self.lock:
                if any(job['status'] in ['queued','running','waiting-for-browser'] for job in self.jobs.values()):
                    raise RuntimeError('Another collector job is running')
                identity=str(uuid.uuid4())
                self._add({'id':identity,'platform':'combined','status':'queued','phase':'queued','progress':0,'createdAt':now()})
            self.worker.submit(self._run_combined,identity,normalized)
            return self.get(identity)
        platform = options.get("platform")
        identity = options.get("handle") if platform == "fomo" else options.get("userId")
        if platform not in ["pump", "fomo"] or not isinstance(identity, str) or not (HANDLE if platform == "fomo" else UUID).fullmatch(identity):
            raise ValueError("Provide a Fomo handle or verified Pump profile UUID")
        transport = options.get("transport", "http")
        if transport not in ["http", "browser"]:
            raise ValueError("Transport must be http or browser")
        budget = options.get("maxRequests", 200)
        if type(budget) is not int or not 1 <= budget <= 200 or type(options.get("refresh", False)) is not bool:
            raise ValueError("Use a request budget of 1–200 and a boolean refresh flag")
        pages = options.get("maxPages", 200 if platform == "fomo" else 100)
        if type(pages) is not int or not 1 <= pages <= 200:
            raise ValueError("Use a page cap of 1–200")
        if type(options.get("editorial", True)) is not bool:
            raise ValueError("Use a boolean editorial flag")
        extra = options.get("tradeIds", [])
        if not isinstance(extra, list) or len(extra) > 8 or any(not isinstance(i, str) or not UUID.fullmatch(i) for i in extra):
            raise ValueError("Supplemental trade IDs must be a list of at most eight UUIDs")
        with self.lock:
            if any(job["status"] in ["queued", "running", "waiting-for-browser"] for job in self.jobs.values()):
                raise RuntimeError("Another collector job is running")
            identity_id = str(uuid.uuid4())
            job = {"id": identity_id, "platform": platform, "profile": identity, "status": "queued", "createdAt": now()}
            self._add(job)
        self.worker.submit(self._run, identity_id, {**options, "platform": platform, "identity": identity, "transport": transport, "maxRequests": budget, "maxPages": pages})
        return self.get(identity_id)

    def get(self, identity):
        with self.lock:
            return dict(self.jobs[identity])

    def _update(self, identity, **values):
        with self.lock:
            updated = {**self.jobs[identity], **values}
            try:
                atomic_json(self.folder / (identity + '.json'), updated)
            except RuntimeError:
                self.jobs[identity].update(status='failed', error='Durable storage is unavailable; retry later.')
                raise
            self.jobs[identity] = updated

    def _run_combined(self, identity, options):
        from .pipeline import generate_wrap
        from .combined import InsufficientData
        try:
            self._update(identity,status='running',startedAt=now())
            kwargs={'env_file':self.env_file} if self.env_file else {}
            result=generate_wrap(self.root,options,progress=lambda **values:self._update(identity,**values),**kwargs)
            if result.get('editorial', {}).get('status') == 'insufficient-supported-cards':
                raise InsufficientData(result['editorial']['message'])
            if self.jobs[identity].get('owner'):
                saving=time.perf_counter()
                model = self.wrap_loader(result['wrapId'])
                edition = self.library.save(self.jobs[identity]['owner'], model)
                result.update(sourceWrapId=result['wrapId'], wrapId=edition['id'], wrapUrl='/ready/' + edition['id'])
                if isinstance(result.get('timings'),dict):
                    result['timings']['editionSaveSeconds']=round(time.perf_counter()-saving,6)
            self._update(identity,status='complete',phase='complete',progress=100,completedAt=now(),**result)
        except InsufficientData as error:
            self._update(identity,status='insufficient-data',completedAt=now(),error=str(error))
        except AccessRequired as error:
            self._update(identity,status='authentication-required',completedAt=now(),error=str(error),access=error.public())
        except RetryLater as error:
            self._update(identity,status='rate-limited',completedAt=now(),error=str(error),retry=error.public())
        except (FetchError,ValueError,FlowError) as error:
            logging.exception('Story generation failed for %s', identity)
            self._update(identity,status='failed',completedAt=now(),error=str(error))
        except Exception:
            self._update(identity,status='failed',completedAt=now(),error='Wrap generation failed; previous published snapshots were preserved')

    def _run(self, job_id, options):
        bridge = None
        try:
            if options["transport"] == "browser":
                from .browser_transport import BrowserTransport
                bridge = BrowserTransport()
                self._update(job_id, status="waiting-for-browser", browserUrl=bridge.origin)
            else:
                self._update(job_id, status="running")
            platform, identity = options["platform"], options["identity"]
            from .fomo_session import FomoSession
            session = FomoSession(self.root / ".env.local") if platform == "fomo" and bridge is None else None
            client = SocialClient(platform, self.root / ".cache" / platform, options["maxRequests"],
                                  options.get("refresh", False), credentials(platform, self.root / ".env.local"), bridge, session=session,
                                  rate_gate=SOCIAL_GATES[platform] if bridge is None else None)
            source = (collect_fomo(client, identity, max_pages=options.get("maxPages", 200), extra_trade_ids=options.get("tradeIds", [])) if platform == "fomo"
                      else collect_pump(client, identity, max_pages=options.get("maxPages", 100)))
            artwork = None
            editorial = None
            if platform == "fomo":
                from .fomo_wrap import build_fomo_wrap
                from .artwork import cache_fomo_artwork
                model = build_fomo_wrap(source, include_candidates=True)
                artwork = cache_fomo_artwork(source, model, self.root / "web")
                if options.get("editorial", True):
                    from .editorial import curate_if_configured
                    editorial = curate_if_configured(model, self.root)
            published_identity = source["profile"]["userHandle"] if platform == "fomo" else source["profileId"]
            atomic_json(self.root / "outputs/social" / platform / (published_identity + ".json"), source)
            self._update(job_id, status="complete", completedAt=now(), coverage=source["coverage"],
                         ingestion=source["ingestion"], artwork=artwork, editorial=editorial,
                         wrapUrl="/?wrap=" + published_identity if platform == "fomo" else None)
        except AccessRequired as error:
            self._update(job_id, status="authentication-required", completedAt=now(), error=str(error), access=error.public())
        except RetryLater as error:
            self._update(job_id, status="rate-limited", completedAt=now(), error=str(error), retry=error.public())
        except FetchError as error:
            self._update(job_id, status="failed", completedAt=now(), error=str(error))
        except Exception:
            self._update(job_id, status="failed", completedAt=now(), error="Collection or validation failed. Previous published data was preserved.")
        finally:
            if bridge:
                bridge.close()
