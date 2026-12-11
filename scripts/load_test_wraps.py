"""Operator-only local load test with synthetic requesters and real providers.

No Clerk users/sessions are created. The trusted-gateway identity is simulated
only on an ephemeral loopback server, with jobs/library in an isolated root.
Use --live explicitly. Credentials are consumed from the existing enrollment;
they are never copied into the test root, logs or reports.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import statistics
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def percentile(values,p):
    values=sorted(values)
    index=(len(values)-1)*p
    lower=int(index);upper=min(len(values)-1,lower+1)
    return values[lower]+(values[upper]-values[lower])*(index-lower)


def distribution(values):
    return {key:round(value,4) for key,value in {
        'min':min(values),'median':statistics.median(values),'p95':percentile(values,.95),
        'max':max(values),'mean':statistics.mean(values)}.items()}


def execute(output,count):
    from baglore import ui
    from baglore.jobs import IngestionJobs
    from baglore.ingest import COINGECKO_GATE
    from baglore.social import SOCIAL_GATES
    from baglore.storage import allowed

    # Importing ui initializes an idle default manager. Do not use its library.
    ui.JOBS.worker.shutdown(wait=True)
    work=output/'runtime';work.mkdir(parents=True,exist_ok=True)
    (work/'web').symlink_to(ROOT/'web',target_is_directory=True)
    ui.ROOT=work;ui.WEB=ROOT/'web'
    manager=IngestionJobs(work,lambda identity:ui.get_wrap(identity),env_file=ROOT/'.env.local')
    ui.JOBS=manager;ui.LIBRARY=manager.library

    class QuietHandler(ui.Handler):
        def log_message(self,*args):pass

    server=ThreadingHTTPServer(('127.0.0.1',0),QuietHandler)
    server.local_preview=False;server.public_origin=None;server.local_app_origin=None
    serving=threading.Thread(target=server.serve_forever,daemon=True);serving.start()
    origin='http://127.0.0.1:'+str(server.server_port)
    run=uuid.uuid4().hex[:10]
    inputs={'pump':'https://pump.fun/profile/thearyanag','fomo':'https://fomo.family/profile/_0xaryan',
            'timezone':'Asia/Calcutta'}
    status_latencies=[]

    def api(owner,path,body=None):
        headers={'X-Trenchbook-User':owner,'X-Trenchbook-Generation':'1','Origin':origin}
        data=None
        if body is not None:
            headers['Content-Type']='application/json';data=json.dumps(body).encode()
        request=Request(origin+path,data=data,headers=headers,method='POST' if body is not None else 'GET')
        began=time.perf_counter()
        try:
            with urlopen(request,timeout=30) as response:
                return response.status,json.load(response),time.perf_counter()-began
        except HTTPError as error:
            return error.code,json.load(error),time.perf_counter()-began

    def submit(index):
        owner='user_Load'+run+str(index)
        code,body,latency=api(owner,'/api/me/jobs',{**inputs,'requestKey':str(uuid.uuid4())})
        if code!=202:raise RuntimeError('Submission rejected: '+str(code)+' '+body.get('code','unknown'))
        return {'owner':owner,'jobId':body['id'],'acceptanceSeconds':latency,'position':index}

    def monitor(entries,label):
        pending={entry['jobId']:entry for entry in entries};deadline=time.monotonic()+900
        peak=0;last_print=0
        while pending:
            if time.monotonic()>deadline:raise RuntimeError('Load test exceeded 15 minutes')
            with manager.lock:
                running=sum(j['status']=='running' for j in manager.jobs.values())
                peak=max(peak,running)
            with ThreadPoolExecutor(max_workers=min(20,len(pending))) as pollers:
                checks=list(pollers.map(lambda entry:(entry,api(entry['owner'],'/api/me/jobs/'+entry['jobId'])),pending.values()))
            for entry,(code,job,latency) in checks:
                status_latencies.append(latency)
                if code!=200:raise RuntimeError('Job polling failed: '+str(code))
                if job['status'] not in ('queued','running','waiting-for-browser'):
                    entry['job']=job;del pending[entry['jobId']]
            if time.monotonic()-last_print>=10 or not pending:
                print(json.dumps({'phase':label,'finished':len(entries)-len(pending),'total':len(entries),
                                  'running':running,'waiting':max(0,len(pending)-running)}),flush=True)
                last_print=time.monotonic()
            if pending:time.sleep(1.8)
        return peak

    def analyze(entries):
        rows=[]
        for entry in entries:
            job=entry['job'];row={'position':entry['position'],'jobId':job['id'],'status':job['status'],
                                 'acceptanceSeconds':entry['acceptanceSeconds'],'createdAt':job['createdAt'],
                                 'startedAt':job.get('startedAt'),'completedAt':job['completedAt']}
            parse=lambda value:datetime.fromisoformat(value)
            row['queueSeconds']=(parse(job.get('startedAt',job['createdAt']))-parse(job['createdAt'])).total_seconds()
            row['totalSeconds']=(parse(job['completedAt'])-parse(job['createdAt'])).total_seconds()
            row['processingSeconds']=row['totalSeconds']-row['queueSeconds']
            if job['status']=='complete':
                code,model,_=api(entry['owner'],'/api/me/wraps/'+job['wrapId'])
                if code!=200:raise RuntimeError('Completed edition could not load')
                foreign,_,_=api('user_ForeignProbe','/api/me/wraps/'+job['wrapId'])
                if foreign!=404:raise RuntimeError('Foreign edition was accessible')
                receipt=work/'.cache/generated-sources'/job['sourceWrapId']/'generation.json'
                if not allowed(receipt.relative_to(work).as_posix()):raise RuntimeError('Receipt is not durable-state compatible')
                row.update(editionId=job['wrapId'],sourceWrapId=job['sourceWrapId'],
                           chapters=len(model['defaultSelection']),selectedCardIds=model['defaultSelection'],stats=model['stats'],
                           editorialStatus=job['editorial']['status'],editorialRequests=job['editorial'].get('requests'),
                           ingestion=job['ingestion'],timings=job['timings'])
            else:row.update(error=job.get('error'),phase=job.get('phase'))
            rows.append(row)
        return rows

    try:
        control=submit(1000);monitor([control],'single-wrap-control');control_rows=analyze([control])
        if control_rows[0]['status']!='complete':raise RuntimeError('Live control failed: '+str(control_rows[0].get('error')))
        began=time.perf_counter();batch_clock=time.monotonic()
        with ThreadPoolExecutor(max_workers=count) as senders:entries=list(senders.map(submit,range(count)))
        admitted=time.perf_counter()-began
        overflow_code,overflow,_=api('user_Overflow'+run,'/api/me/jobs',{**inputs,'requestKey':str(uuid.uuid4())})
        print(json.dumps({'phase':'burst-admitted','accepted':len(entries),'admissionSeconds':admitted,
                          'overflowHttp':overflow_code,'overflowCode':overflow.get('code')}),flush=True)
        peak=monitor(entries,'twenty-submission-burst');elapsed=time.perf_counter()-began
        rows=analyze(entries);trace=[r for r in COINGECKO_GATE.metrics(trace=True)['trace'] if r['start']>=batch_clock]
        starts=sorted(row['start'] for row in trace)
        rolling=max((sum(a<=b<a+60 for b in starts) for a in starts),default=0)
        events=sorted([(r['start'],1) for r in trace]+[(r['end'],-1) for r in trace]);active=http_peak=0
        for _,delta in events:active+=delta;http_peak=max(http_peak,active)
        completed=[row for row in rows if row['status']=='complete']
        completion_span=(max(datetime.fromisoformat(r['completedAt']) for r in rows)-
                         min(datetime.fromisoformat(r['createdAt']) for r in rows)).total_seconds()
        same_selection=all(row['selectedCardIds']==control_rows[0]['selectedCardIds'] for row in completed)
        report={'scope':'Real HTTP/provider/editorial pipeline; 20 synthetic requester IDs repeat Aryan-sized data. X login and browser load are not simulated.',
                'configuration':{'coingeckoRpm':COINGECKO_GATE.per_minute,'sharedRequestSlots':COINGECKO_GATE.concurrency,
                                 'wrapWorkers':manager.max_workers,'unfinishedCapacity':manager.capacity,
                                 'socialProviderRpm':{k:v.per_minute for k,v in SOCIAL_GATES.items()}},
                'inputs':inputs,'singleControl':control_rows[0],'accepted':len(entries),'admissionSeconds':admitted,
                'overflow':{'httpStatus':overflow_code,'code':overflow.get('code')},'peakRunningWraps':peak,
                'completed':len(completed),'failed':len(rows)-len(completed),'wallSeconds':elapsed,
                'jobsCompletedSeconds':completion_span,
                'completionThroughputPerMinute':60*len(completed)/elapsed,
                'queueSeconds':distribution([r['queueSeconds'] for r in rows]),
                'processingSeconds':distribution([r['processingSeconds'] for r in rows]),
                'endToEndSeconds':distribution([r['totalSeconds'] for r in rows]),
                'statusApiSeconds':distribution(status_latencies),
                'coingecko':{'requests':len(trace),'httpStatuses':dict(Counter(str(r['status']) for r in trace)),
                             'peakHttpConcurrency':http_peak,'maxStartsInRollingMinute':rolling},
                'uniqueSourceSnapshots':len({row['sourceWrapId'] for row in completed}),
                'privateEditionsIsolated':True,'sameSelectionAsControl':same_selection,'results':rows,
                'limitations':['Same public profile workload repeated; this is not a mix of twenty distinct or very large trading histories.',
                               'Fresh local reads can still benefit from the provider\'s own upstream caches.',
                               'Local disk and host CPU; Cloudflare startup, R2 writes, X login and simultaneous video exports are not load-tested.',
                               'Artwork is already cached. Pump/Fomo/CoinGecko data is refreshed on every generation.']}
        (output/'load-test.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({k:v for k,v in report.items() if k not in ['results','singleControl','inputs']},indent=2),flush=True)
        assert overflow_code==429 and overflow.get('code')=='queue-full'
        assert peak==4 and http_peak<=8 and rolling<=500
        assert len(completed)==count and report['uniqueSourceSnapshots']==count
        assert all(r['editorialStatus']=='curated' and all(p['cacheHits']==0 for p in r['ingestion'].values()) for r in completed)
    finally:
        manager.worker.shutdown(wait=True)
        server.shutdown();server.server_close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Make real paid/provider requests; requires the normal local backend to be paused')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if not args.live:
        print(json.dumps({'plan':'One live control, then 20 fresh real-data generations behind the normal four-worker queue.',
                          'coingeckoRequestsExpected':1365,'simulatedAccounts':21,'output':str(args.output)}));return
    output=args.output.resolve()
    if not output.is_relative_to(ROOT/'outputs') or output.exists():
        parser.error('Use a new output directory under this project\'s outputs/')
    # A second process must not spend from the same key outside this test's gate.
    import socket
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1',8766))==0:
            parser.error('Pause the normal local backend before the live load test')
    output.mkdir(parents=True)
    execute(output,20)


if __name__=='__main__':main()
