"""Exercise a credential-free Linux image with an existing public wrap."""
import argparse
import http.client
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', default='baglore-cloudflare:local')
    parser.add_argument('--wrap')
    args = parser.parse_args()
    from baglore.ui import get_wrap
    slug = args.wrap or next((ROOT/'.cache/wraps').glob('*.json')).stem
    model = get_wrap(slug)
    name = 'baglore-smoke-' + uuid.uuid4().hex[:10]
    receipt = {'image':args.image,'wrapId':slug,'status':'running'}
    def docker(*command, data=None):
        return subprocess.run(['docker', *command], input=data, check=True, capture_output=True, timeout=45).stdout
    try:
        docker('run','--rm','-d','--platform','linux/amd64','--name',name,'--label','baglore.smoke=true',
               '-p','127.0.0.1::8080',args.image)
        base='http://'+docker('port',name,'8080/tcp').decode().strip()
        inject='import pathlib,sys; p=pathlib.Path("/app/.cache/wraps/'+slug+'.json"); p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(sys.stdin.buffer.read())'
        docker('exec','-i',name,'python3','-c',inject,data=json.dumps(model).encode())
        def read(path, data=None, headers=None):
            request=urllib.request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,
                headers={'Content-Type':'application/json','Host':'127.0.0.1:8080','Origin':'http://127.0.0.1:8080',**(headers or {})})
            return urllib.request.urlopen(request,timeout=30)
        for attempt in range(100):
            try:
                with read('/health') as response: receipt['health']=json.load(response)
                break
            except (OSError, http.client.RemoteDisconnected):
                time.sleep(.2)
        else:
            raise RuntimeError('Container did not become ready')
        with read('/api/wraps/'+slug) as response: served=json.load(response)
        receipt['readerCards']=len(served['cards'])
        options={'wrap':slug,'snapshotId':served['snapshotId'],'cards':['cover','summary'],
                 'amounts':False,'handle':False,'music':True,'motion':False,'timezone':'UTC'}
        with read('/api/exports',options) as response: job=json.load(response)
        print(json.dumps({'phase':'video','jobId':job['id'],'readerCards':receipt['readerCards']}),flush=True)
        for attempt in range(90):
            with read('/api/exports/'+job['id']) as response: job=json.load(response)
            if job['status'] in ('complete','failed'):
                break
            time.sleep(2)
        if job['status']!='complete':
            log=docker('exec',name,'tail','-n','12','/app/.cache/video-exports/'+job['id']+'/render.log').decode()
            receipt.update(status='failed',videoStatus=job['status'],rendererDiagnostic=log[-2500:])
            raise RuntimeError('Container video smoke test failed')
        with read(job['videoUrl'],headers={'Range':'bytes=0-31'}) as response:
            assert response.status==206 and len(response.read())==32
        with read(job['downloadUrl']) as response:
            assert 'attachment' in response.headers.get('Content-Disposition','')
            assert len(response.read())==job['bytes']
        probe=json.loads(docker('exec',name,'ffprobe','-v','error','-show_entries',
            'format=duration:stream=codec_name,codec_type,width,height','-of','json',
            '/app/.cache/video-exports/'+job['id']+'/film.mp4'))
        video=next(s for s in probe['streams'] if s['codec_type']=='video')
        audio=next(s for s in probe['streams'] if s['codec_type']=='audio')
        assert (video['codec_name'],video['width'],video['height'])==('h264',1080,1920)
        assert audio['codec_name']=='aac'
        receipt.update(status='passed',video=probe,videoBytes=job['bytes'],rangeServing=True,attachmentDownload=True)
        print(json.dumps(receipt),flush=True)
    except Exception as error:
        receipt.update(status='failed',errorType=type(error).__name__)
        raise
    finally:
        subprocess.run(['docker','rm','-f',name],capture_output=True,timeout=30)
        folder=ROOT/'outputs/baglore-cloudflare-2026-12-07'
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'local-smoke.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    main()
