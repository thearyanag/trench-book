"""Verify the protected hosted flow without printing credentials or cookie values."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from baglore.ingest import NoRedirect


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True)
    parser.add_argument('--pump')
    parser.add_argument('--fomo')
    parser.add_argument('--full',action='store_true')
    args=parser.parse_args()
    origin=args.url.rstrip('/')
    if not origin.startswith('https://') or origin.count('/')!=2:raise SystemExit('Use the canonical HTTPS origin')
    secret_file=ROOT/'.cache/cloudflare/worker-secrets.json'
    if secret_file.stat().st_mode & 0o077:raise SystemExit('Secrets file must be owner-only')
    password=json.loads(secret_file.read_text())['PREVIEW_PASSWORD']
    authorization='Basic '+base64.b64encode(('baglore:'+password).encode()).decode()
    folder=ROOT/'outputs/baglore-cloudflare-2026-12-07'
    receipt_path=folder/'hosted-verification.json'
    receipt=json.loads(receipt_path.read_text()) if receipt_path.exists() else {'origin':origin}
    if receipt['origin']!=origin:raise SystemExit('Existing verification belongs to another origin')
    receipt.pop('errorType',None)
    receipt['status']='running'
    opener=build_opener(NoRedirect)
    def save():receipt_path.write_text(json.dumps(receipt,indent=2)+'\n')
    def request(path,body=None,headers=None,authenticated=True):
        fields={'Origin':origin,'User-Agent':'Baglore-host-verification/1.0',
                **({'Authorization':authorization} if authenticated else {}),**(headers or {})}
        data=None
        if body is not None:
            fields['Content-Type']='application/json'
            data=json.dumps(body).encode()
        return opener.open(Request(origin+path,data=data,headers=fields),timeout=90)
    def get(path,body=None):
        with request(path,body) as response:return json.load(response)
    def ready():
        for attempt in range(120):
            try:
                health=get('/health')
                if health.get('status')=='ready':return health
            except (HTTPError,URLError,TimeoutError):pass
            if attempt%6==0:print(json.dumps({'phase':'waiting-for-container','attempt':attempt}),flush=True)
            time.sleep(5)
        raise RuntimeError('Hosted backend did not become ready')
    def poll(path,kind):
        previous=None
        for attempt in range(450):
            status=get(path)
            state=(status.get('status'),status.get('phase'))
            if state!=previous:
                print(json.dumps({'phase':kind,'status':state[0],'stage':state[1],'progress':status.get('progress')}),flush=True)
                previous=state
            if status['status']=='complete':return status
            if status['status'] not in ('queued','running','rendering','waiting-for-browser'):
                receipt[kind+'Failure']=status;save()
                raise RuntimeError('Hosted '+kind+' did not complete')
            time.sleep(2)
        raise RuntimeError('Hosted '+kind+' remains active; resume using its saved job ID')
    try:
        try:
            with request('/',authenticated=False):raise RuntimeError('Preview is not protected')
        except HTTPError as error:
            assert error.code==401
            error.close()
        receipt['unauthorizedStatus']=401
        receipt['health']=ready();save()
        models=get('/api/wraps')
        receipt['initialWraps']=len(models)
        checks=get('/__ops/access',{})
        receipt['providerAccess']=checks;save()
        print(json.dumps({'phase':'provider-access',**checks}),flush=True)
        if any(c['status']!='verified' for c in checks['checks']):
            raise RuntimeError('A provider rejected direct access from the hosted container')
        if not args.full:return
        if not receipt.get('ingestionJobId'):
            job=get('/api/ingestion/jobs',{'platform':'combined','pump':args.pump,'fomo':args.fomo,
                'refresh':True,'editorial':True,'budgets':{'coingecko':160,'pump':100,'fomo':200}})
            receipt['ingestionJobId']=job['id'];save()
        ingestion=poll('/api/ingestion/jobs/'+receipt['ingestionJobId'],'ingestion')
        receipt['ingestion']=ingestion;save()
        model=get('/api/wraps/'+ingestion['wrapId'])
        receipt['wrapId']=model['id']
        receipt['selectedCards']=model['defaultSelection']
        receipt['editorialStatus']=model.get('editorial',{}).get('status');save()
        if not receipt.get('videoJobId'):
            job=get('/api/exports',{'wrap':model['id'],'snapshotId':model['snapshotId'],
                'cards':model['defaultSelection'],'amounts':True,'handle':True,'music':True,
                'motion':True,'timezone':model['period']['timezone']})
            receipt['videoJobId']=job['id'];save()
        video=poll('/api/exports/'+receipt['videoJobId'],'video')
        receipt['video']=video;save()
        with request(video['videoUrl'],headers={'Range':'bytes=0-31'}) as response:
            assert response.status==206 and len(response.read())==32
        with request(video['downloadUrl']) as response:
            assert 'attachment' in response.headers.get('Content-Disposition','')
            data=response.read()
        assert len(data)==video['bytes']
        movie=folder/'cloud-full-wrap.mp4';movie.write_bytes(data)
        digest=hashlib.sha256(data).hexdigest()
        probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
            'format=duration:stream=codec_name,codec_type,width,height','-of','json',str(movie)]))
        picture=next(s for s in probe['streams'] if s['codec_type']=='video')
        audio=next(s for s in probe['streams'] if s['codec_type']=='audio')
        assert (picture['codec_name'],picture['width'],picture['height'])==('h264',1080,1920)
        assert audio['codec_name']=='aac'
        receipt.update(videoProbe=probe,videoSha256=digest,rangeServing=True,attachmentDownload=True);save()
        assert not get('/health')['activeJobs']
        assert get('/__ops/restart',{})['status']=='stopped'
        ready()
        assert get('/api/ingestion/jobs/'+receipt['ingestionJobId'])['status']=='complete'
        assert get('/api/exports/'+receipt['videoJobId'])['status']=='complete'
        assert get('/api/wraps/'+model['id'])['snapshotId']==model['snapshotId']
        with request(video['videoUrl']) as response:restored=response.read()
        assert hashlib.sha256(restored).hexdigest()==digest
        receipt.update(status='passed',restartRecovery=True);save()
        print(json.dumps({'phase':'verified','origin':origin,'wrapId':model['id'],
                          'selectedCards':len(model['defaultSelection']),'videoBytes':len(data),
                          'restartRecovery':True}),flush=True)
    except Exception as error:
        receipt.update(status='failed',errorType=type(error).__name__);save()
        raise


if __name__=='__main__':main()
