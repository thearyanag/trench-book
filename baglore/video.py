"""Bounded local MP4 exports of canonical public wrap snapshots."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
from functools import cached_property
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import subprocess
import threading
import uuid
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from .storage import persist_file, ensure_file

VIDEO_WORKERS = 4
VIDEO_CAPACITY = 20  # Includes rendering and queued jobs. Only manual jobs wait.


def now():
    return datetime.now(timezone.utc).isoformat()


def snapshot_id(model):
    semantic = {k:v for k,v in model.items() if k not in ('editorial','snapshotId','generation')}
    return hashlib.sha256(json.dumps(semantic,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def validate_options(options, model):
    keys={'wrap','snapshotId','cards','amounts','handle','music','motion','timezone'}
    if set(options)!=keys or options['wrap']!=model['id'] or options['snapshotId']!=snapshot_id(model):
        raise ValueError('The wrap changed. Reload it before exporting.')
    ids=options['cards']
    if (not isinstance(ids,list) or not 2<=len(ids)<=36 or any(not isinstance(x,str) for x in ids)
            or len(set(ids))!=len(ids) or not {'cover','summary'}<=set(ids)
            or not set(ids)<={c['id'] for c in model['cards']}):
        raise ValueError('Choose supported moments, including the opening and recap.')
    if any(type(options[k]) is not bool for k in ('amounts','handle','music','motion')):
        raise ValueError('Use boolean sharing options.')
    try:
        if not isinstance(options['timezone'],str) or len(options['timezone'])>80:
            raise ValueError('Invalid timezone')
        ZoneInfo(options['timezone'])
    except (ZoneInfoNotFoundError,ValueError):
        raise ValueError('Choose a supported timezone.') from None
    selected=deepcopy(model)
    selected['cards']=[c for c in selected['cards'] if c['id'] in ids]
    selected['defaultSelection']=[c['id'] for c in selected['cards']]
    return selected


def gain_expression(chapters, name, fade):
    value='1' if chapters[0]['arrangement']==name else '0'
    previous=int(chapters[0]['arrangement']==name)
    for chapter in chapters[1:]:
        target=int(chapter['arrangement']==name)
        if target==previous:
            continue
        start=chapter['start']
        ramp=f'{previous}+({target-previous})*(t-{start:.9f})/{fade:.9f}'
        value=f'if(lt(t,{start:.9f}),{value},if(lt(t,{start+fade:.9f}),{ramp},{target}))'
        previous=target
    return value


def verify_video(file, plan, music):
    """Reject a truncated video track even when the music masks it in the MP4 duration."""
    probe = subprocess.run(['ffprobe','-v','error','-of','json','-show_entries',
        'stream=codec_type,codec_name,width,height,start_time,duration',str(file)],
        check=True,capture_output=True,timeout=20)
    streams = json.loads(probe.stdout)['streams']
    expected = {'video':'h264', **({'audio':'aac'} if music else {})}
    if len(streams)!=len(expected) or {s['codec_type']:s['codec_name'] for s in streams}!=expected:
        raise ValueError('Unexpected video tracks')
    for track in streams:
        if track['codec_type']=='video' and (track['width'],track['height'])!=(1080,1920):
            raise ValueError('Unexpected frame size')
        if not (abs(float(track['start_time']))<=0.001 and abs(float(track['duration'])-plan['duration'])<=0.025):
            raise ValueError('Unexpected track timing')


class VideoExports:
    def __init__(self, root, get_model):
        self.root=Path(root);self.folder=self.root/'.cache/video-exports';self.get_model=get_model
        self.jobs={};self.lock=threading.Lock()
        self.worker=ThreadPoolExecutor(max_workers=VIDEO_WORKERS,thread_name_prefix='baglore-video')
        # A browser fallback needs more memory than a native render.
        self.browser_slot=threading.Semaphore(1)
        for path in self.folder.glob('*/status.json'):
            try:
                record=json.loads(path.read_text())
                if str(uuid.UUID(record['id']))!=path.parent.name:continue
                if record['status'] not in ('complete','failed','interrupted'):
                    record.update(status='interrupted',phase='interrupted',completedAt=now(),
                                  error='The worker restarted. Create the video again from your saved wrap.')
                    from .social import atomic_json
                    atomic_json(path,record)
                self.jobs[record['id']]=record
            except (ValueError,KeyError,OSError):
                continue

    def _revision(self):
        files=['web/cards.js','web/card-copy.js','web/fomo-cards.js','web/motion.js','web/music.js',
               'web/recap.js','web/finale.js','web/edition-title.js','web/scrapbook.js','web/scrapbook-pages.js',
               'web/scrapbook-activity.js','web/scrapbook-trades.js','web/scrapbook-history.js',
               'web/video-plan.js','web/render-video.html','web/render-video.js',
               'scripts/render_wrap_video.mjs','scripts/video/render.mjs','scripts/video/scene.mjs',
               'scripts/video/layers.mjs','scripts/video/timing.mjs',
               'baglore/video.py','package-lock.json','web/assets/music/baglore-groove/manifest.json']
        files+=['web/assets/fonts/BarlowCondensed-ExtraBold.ttf','web/assets/fonts/DM-Sans.ttf',
                'web/assets/fonts/IBMPlexMono-Medium.ttf','web/assets/fonts/InstrumentSerif-Italic.ttf']
        files+=['web/assets/music/baglore-groove/'+name+'.wav' for name in ('full','light','sparse')]
        files+=['web/assets/art/scrapbook/'+name+'.webp' for name in ('eye','paper','tape')]
        digest=hashlib.sha256()
        for file in files:
            digest.update((self.root/file).read_bytes())
        return digest.hexdigest()

    @cached_property
    def renderer_revision(self):
        # Assets are immutable for the lifetime of a deployed container.
        return self._revision()

    def submit(self, options, owner=None, model_override=None, *, background=False):
        if owner is not None:
            from .library import user_id
            owner=user_id(owner)
        if not isinstance(options,dict) or not isinstance(options.get('wrap'),str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',options['wrap']):
            raise ValueError('Choose a valid wrap.')
        if type(background) is not bool or background and (not owner or not options['wrap'].startswith('book-')):
            raise ValueError('Only saved editions can prepare a video during playback.')
        try:
            model=model_override if model_override is not None else self.get_model(options['wrap'])
        except (KeyError,OSError):
            raise ValueError('The wrap is unavailable.') from None
        model=validate_options(options,model)
        # Even an older client with saved dollar settings gets a shareable video.
        options={**options,'amounts':False}
        signature=hashlib.sha256(json.dumps({'options':options,'owner':owner,'source':snapshot_id(model),'renderer':self.renderer_revision},sort_keys=True).encode()).hexdigest()
        with self.lock:
            for job in self.jobs.values():
                if job['signature']==signature and job['status'] not in ('failed','interrupted'):
                    return self._public(job)
            for path in self.folder.glob('*/status.json'):
                try:
                    job=json.loads(path.read_text())
                    if job['signature']==signature and job['status']=='complete' and (path.parent/'film.mp4').is_file():
                        self.jobs[job['id']]=job;return self._public(job)
                except (OSError,ValueError,KeyError):
                    continue
            active=[j for j in self.jobs.values() if j['status'] not in ('complete','failed','interrupted')]
            if len(active)>=VIDEO_CAPACITY:
                from .library import FlowError
                raise FlowError('export-busy','The video queue is full. Try again shortly.',409)
            if owner:
                from .library import FlowError
                own=[j for j in self.jobs.values() if j.get('owner')==owner]
                today=sum(j['createdAt'].startswith(now()[:10]) for j in own)
                # Speculative work never queues, reserves the last daily export for
                # an explicit request and runs at most once per edition/revision.
                if background and (len(active)>=VIDEO_WORKERS or today>=4 or
                        any(j.get('owner')==owner for j in active) or any(
                        j.get('wrapId')==model['id'] and j.get('renderer')==self.renderer_revision for j in own)):
                    raise FlowError('export-deferred','Save the video from your recap.',409)
                if any(j.get('owner')==owner and not j.get('background') for j in active):
                    raise FlowError('export-active','Your other video is still being prepared.',409)
                if today>=5:
                    raise FlowError('export-limit','You have prepared five videos today. Please try again tomorrow.',429)
            identity=str(uuid.uuid4());folder=self.folder/identity;folder.mkdir(parents=True,exist_ok=True,mode=0o700)
            public_name = str(model.get('profile', {}).get('handle', 'trader')).lstrip('@') if options['handle'] else 'trader'
            public_name = re.sub(r'[^A-Za-z0-9_-]', '-', public_name)[:60] or 'trader'
            job={'id':identity,'signature':signature,'renderer':self.renderer_revision,'status':'queued','phase':'preparing','progress':0,
                 'createdAt':now(),'cards':len(model['cards']),
                 'filename':f"trenchbook-{public_name}-wrap.mp4"}
            if owner:
                job.update(owner=owner,wrapId=model['id'],options=deepcopy(options))
                if background:
                    job['background']=True
            from .social import atomic_json
            atomic_json(folder/'status.json',job)
            self.jobs[identity]=job
        self.worker.submit(self._run,identity,model,deepcopy(options))
        return self.get(identity)

    def _public(self, job):
        data={k:v for k,v in job.items() if k not in ('signature','owner','renderer')}
        # Archived films can still be downloaded explicitly, even after a redesign.
        data['currentRenderer']=bool(job.get('renderer') and job['renderer']==self.renderer_revision)
        if job['status']=='complete':
            base=('/api/me/exports/' if job.get('owner') else '/api/exports/')+job['id']
            data.update(videoUrl=base+'/video',downloadUrl=base+'/download',posterUrl=base+'/poster')
        return data

    def get(self, identity, owner=None, strict=False):
        try:
            valid=isinstance(identity,str) and str(uuid.UUID(identity))==identity
        except ValueError:
            valid=False
        if not valid:
            raise KeyError(identity)
        with self.lock:
            if identity not in self.jobs:
                try:
                    job=json.loads((self.folder/identity/'status.json').read_text())
                    if job['id']!=identity or job['status'] not in ('complete','failed','interrupted'):
                        raise KeyError(identity)
                    self.jobs[identity]=job
                except (OSError,ValueError):
                    raise KeyError(identity) from None
            job=self.jobs[identity]
            if owner is not None and (job.get('owner') not in (None,owner) or strict and job.get('owner')!=owner):
                raise KeyError(identity)
            return self._public(job)

    def list_for(self, owner):
        from .library import user_id
        owner=user_id(owner)
        with self.lock:
            return [self._public(j) for j in sorted(self.jobs.values(),key=lambda j:j['createdAt'],reverse=True)
                    if j.get('owner')==owner][:30]

    def file(self, identity, kind, owner=None, strict=False):
        job=self.get(identity,owner,strict)
        if job['status']!='complete' or kind not in ('video','download','poster'):
            raise KeyError(identity)
        path=self.folder/identity/('poster.jpg' if kind=='poster' else 'film.mp4')
        if not ensure_file(path):
            raise KeyError(identity)
        return path,job

    def _update(self, identity, **values):
        with self.lock:
            from .social import atomic_json
            updated={**self.jobs[identity],**values}
            try:
                atomic_json(self.folder/identity/'status.json',updated)
            except RuntimeError:
                self.jobs[identity].update(status='failed',error='Durable storage is unavailable; retry later.')
                raise
            self.jobs[identity]=updated

    def _render(self, identity, folder, url, script, options):
        command=['node',str(self.root/script),url,str(folder/'picture.mp4')]
        with (folder/'render.log').open('a') as log:
            print('Renderer',script,file=log,flush=True)
            process=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=log,text=True,cwd=self.root)
            try:
                for line in process.stdout:
                    try:
                        item=json.loads(line)
                        progress=min(86,max(2,int(item['progress'])))
                    except (ValueError,KeyError):
                        continue
                    if progress>self.jobs[identity]['progress']:
                        self._update(identity,phase='rendering',progress=progress,
                                     **({'duration':item['duration']} if 'duration' in item else {}))
                if process.wait()!=0:
                    raise RuntimeError('Renderer failed')
            finally:
                process.stdout.close()
                if process.poll() is None:
                    process.terminate();process.wait(timeout=10)
        metadata=json.loads((folder/'plan.json').read_text());plan=metadata['plan']
        if not 0<plan['duration']<=300:
            raise ValueError('Film duration outside export limit')
        self._update(identity,status='rendering',phase='soundtrack',progress=89)
        final=folder/'film.partial.mp4'
        command=['ffmpeg','-v','error','-y','-i',str(folder/'picture.mp4')]
        if options['music']:
            music=self.root/'web/assets/music/baglore-groove'
            manifest=json.loads((music/'manifest.json').read_text());names=['full','light','sparse']
            for name in names:
                command+=['-stream_loop','-1','-i',str(music/manifest['files'][name])]
            filters=[]
            for i,name in enumerate(names):
                expression=gain_expression(plan['chapters'],name,manifest['crossfadeSeconds'])
                filters.append(f"[{i+1}:a]atrim=duration={plan['duration']:.9f},asetpts=PTS-STARTPTS,asetnsamples=n=256:p=0,volume='{expression}':eval=frame[a{i}]")
            audio=plan['music']
            filters.append(f"[a0][a1][a2]amix=inputs=3:normalize=0:duration=longest,volume={audio['level']},afade=t=in:d={audio['fadeIn']},afade=t=out:st={max(0,plan['duration']-audio['fadeOut']):.9f}:d={audio['fadeOut']}[score]")
            command+=['-filter_complex',';'.join(filters),'-map','0:v:0','-map','[score]','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000']
        else:
            command+=['-map','0:v:0','-c:v','copy','-an']
        command+=['-t',str(plan['duration']),'-movflags','+faststart','-metadata','title=Trenchbook wrapped',str(final)]
        subprocess.run(command,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=180)
        verify_video(final,plan,options['music'])
        subprocess.run(['ffmpeg','-v','error','-y','-ss',str(min(2,plan['duration']/2)),'-i',str(final),
                        '-frames:v','1','-q:v','2',str(folder/'poster.jpg')],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
        return plan

    def _run(self, identity, model, options):
        folder=self.folder/identity;server=None
        try:
            self._update(identity,status='rendering',phase='preparing',progress=2)
            body=json.dumps({'model':model,'options':options},ensure_ascii=False).encode()
            web=(self.root/'web').resolve()
            class RenderHandler(BaseHTTPRequestHandler):
                def do_GET(self):
                    route=unquote(urlsplit(self.path).path)
                    if route=='/__render.json':
                        data,kind=body,'application/json'
                    else:
                        target=(web/route.lstrip('/')).resolve()
                        if (not target.is_relative_to(web) or any(p.startswith('.') for p in route.split('/') if p)
                                or not target.is_file()):
                            self.send_error(404);return
                        data=target.read_bytes();kind=mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
                    self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)))
                    self.end_headers();self.wfile.write(data)
                def log_message(self,*args):
                    pass
            server=ThreadingHTTPServer(('127.0.0.1',0),RenderHandler)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            url=f'http://127.0.0.1:{server.server_port}/render-video.html'
            final=folder/'film.partial.mp4'
            for engine,script in [('native','scripts/video/render.mjs'),('chrome','scripts/render_wrap_video.mjs')]:
                try:
                    if engine=='chrome':
                        with self.browser_slot:
                            plan=self._render(identity,folder,url,script,options)
                    else:
                        plan=self._render(identity,folder,url,script,options)
                    break
                except (RuntimeError,subprocess.SubprocessError,ValueError,KeyError,OSError) as error:
                    if engine=='chrome' or self.jobs[identity]['status']=='failed':
                        raise
                    # Reuse this job and snapshot, but never reuse a partial native render.
                    with (folder/'render.log').open('a') as log:
                        print('Chrome fallback after',type(error).__name__,file=log)
                    for name in ('plan.json','picture.mp4','film.partial.mp4','poster.jpg'):
                        (folder/name).unlink(missing_ok=True)
            final.replace(folder/'film.mp4');(folder/'picture.mp4').unlink()
            persist_file(folder/'film.mp4')
            persist_file(folder/'poster.jpg')
            self._update(identity,status='complete',phase='complete',progress=100,engine=engine,duration=plan['duration'],
                         bytes=(folder/'film.mp4').stat().st_size,completedAt=now())
        except Exception:
            (folder/'film.partial.mp4').unlink(missing_ok=True)
            self._update(identity,status='failed',phase='failed',progress=0,completedAt=now(),
                         error='The video couldn’t export. Please try again.')
        finally:
            if server:
                server.shutdown();server.server_close()
            with self.lock:
                record=dict(self.jobs[identity])
            from .social import atomic_json
            atomic_json(folder/'status.json',record)
