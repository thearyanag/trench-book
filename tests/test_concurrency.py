from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal, localcontext
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from baglore.common import iso
from baglore.concurrency import RequestGate, Timeline, ordered_map
from baglore.enrich import enrich
from baglore.ingest import CoinGecko, FetchError, fetch_history
from baglore.pipeline import _collect, generation_options


class Clock:
    def __init__(self):self.value=100.;self.lock=threading.Lock()
    def now(self):
        with self.lock:return self.value
    def sleep(self,seconds):
        with self.lock:self.value+=seconds


class Response:
    status=200
    def __enter__(self):return self
    def __exit__(self,*_):pass
    def read(self):return b'{"data":[]}'


class ConcurrencyTests(unittest.TestCase):
    def test_ordered_results_keep_decimal_precision_despite_reversed_completion(self):
        first=threading.Event();barrier=threading.Barrier(2);finished=[]
        def work(i):
            barrier.wait(timeout=2)
            if i==0:self.assertTrue(first.wait(2))
            finished.append(i)
            if i==1:first.set()
            return i,str(Decimal(1)/Decimal(7))
        with localcontext() as context:
            context.prec=50
            expected=str(Decimal(1)/Decimal(7))
            result=ordered_map(work,[0,1],2)
        self.assertEqual(finished,[1,0])
        self.assertEqual(result,[(0,expected),(1,expected)])

    def test_pacing_and_retry_cooldown_do_not_allow_a_burst(self):
        clock=Clock();gate=RequestGate(300,4,clock.now,clock.sleep)
        starts=[]
        for _ in range(5):gate.wait();starts.append(clock.now())
        self.assertTrue(all(b-a>=.2-1e-8 for a,b in zip(starts,starts[1:])))
        gate.defer(2);gate.wait()
        self.assertGreaterEqual(clock.now()-starts[-1],2-1e-8)
        gate.wait();self.assertGreaterEqual(clock.now()-starts[-1],2.2-1e-8)

    def test_request_budget_and_in_flight_limit_are_shared_by_all_fetch_threads(self):
        barrier=threading.Barrier(4);lock=threading.Lock();clock=Clock()
        active=peak=calls=0
        class Opener:
            def open(_,request,timeout):
                nonlocal active,peak,calls
                with lock:
                    active+=1;peak=max(peak,active);calls+=1;number=calls
                if number<=4:barrier.wait(timeout=2)
                with lock:active-=1
                return Response()
        with tempfile.TemporaryDirectory() as folder:
            client=CoinGecko('fixture-key',folder,max_requests=5,refresh=True,
                             gate=RequestGate(300,4,clock.now,clock.sleep))
            client.opener=Opener()
            def run(i):
                try:return client.get('/fixture/'+str(i))
                except FetchError:return None
            with ThreadPoolExecutor(max_workers=12) as pool:results=list(pool.map(run,range(12)))
            self.assertEqual(calls,5);self.assertEqual(client.requests,5)
            self.assertEqual(sum(result is not None for result in results),5)
            self.assertEqual(peak,4);self.assertEqual(client.peak_concurrency,4)
            self.assertEqual(len(client.request_timings),5)
            self.assertNotIn('fixture-key',json.dumps(client.request_timings))
            for path in Path(folder).glob('*.json'):json.loads(path.read_text())

    def test_429_retry_uses_shared_gate_and_counts_both_attempts(self):
        clock=Clock();starts=[]
        class Opener:
            def open(_,request,timeout):
                starts.append(clock.now())
                if len(starts)==1:
                    raise HTTPError(request.full_url,429,'limited',{'Retry-After':'2'},io.BytesIO(b'{}'))
                return Response()
        with tempfile.TemporaryDirectory() as folder:
            client=CoinGecko('fixture-key',folder,refresh=True,gate=RequestGate(300,4,clock.now,clock.sleep))
            client.opener=Opener();client.get('/fixture')
            self.assertGreaterEqual(starts[1]-starts[0],2-1e-8)
            self.assertEqual(client.requests,2)
            self.assertEqual([row['status'] for row in client.request_timings],[429,200])

    def test_overlong_retry_after_cancels_further_requests(self):
        clock=Clock()
        class Opener:
            def open(_,request,timeout):
                raise HTTPError(request.full_url,429,'limited',{'Retry-After':'61'},io.BytesIO(b'{}'))
        with tempfile.TemporaryDirectory() as folder:
            client=CoinGecko('fixture-key',folder,refresh=True,gate=RequestGate(300,4,clock.now,clock.sleep))
            client.opener=Opener()
            with self.assertRaises(FetchError):client.get('/first')
            with self.assertRaises(FetchError):client.get('/second')
            self.assertEqual(client.requests,1)
        self.assertEqual(CoinGecko._retry_delay('nan',0),2)
        self.assertEqual(CoinGecko._retry_delay('inf',0),2)

    def test_history_windows_overlap_but_each_cursor_chain_stays_ordered(self):
        barrier=threading.Barrier(4);calls=[];lock=threading.Lock()
        class Client:
            max_workers=4
            def get(_,path,query):
                begin=int(query['from']);cursor=query.get('cursor')
                with lock:calls.append((begin,cursor))
                if cursor is None:barrier.wait(timeout=2)
                else:self.assertEqual(cursor,'cursor-'+str(begin))
                at=begin+(1 if cursor is None else 2)
                return {'data':[{'id':str(at),'attributes':{'block_timestamp':iso(at)}}],
                        'meta':{'next_cursor':'cursor-'+str(begin) if cursor is None else None}}
        records,windows=fetch_history(Client(),'solana','wallet','trades',0,120*86400)
        self.assertEqual([row['row']['id'] for row in records],
                         [str(begin+offset) for begin in range(0,120*86400,30*86400) for offset in (1,2)])
        self.assertEqual(len(windows),4)
        for window in windows:self.assertEqual(window['rows'],2)
        for begin in range(0,120*86400,30*86400):
            self.assertEqual([cursor for start,cursor in calls if start==begin],[None,'cursor-'+str(begin)])

    def test_parallel_enrichment_merges_the_same_categories_candles_and_order(self):
        report={'metrics':{'token_activity':{'solana:a':2,'solana:b':1}},'cards':[],
                'ledger':{'sales':[]},'events':[{'time':10000,'asset_pools':{'solana:a':['pa'],'solana:b':['pb']}}]}
        dataset={'transfers':[],'metadata':{},'period':{'to':iso(20000)},'candles':{}}
        barrier=threading.Barrier(4)
        class Client:
            hits=0
            def __init__(self,workers):self.max_workers=workers;self.requests=0;self.lock=threading.Lock()
            def get(self,path,params=None):
                with self.lock:self.requests+=1
                if '/tokens/multi/' in path:
                    return {'data':[{'attributes':{'address':address,'coingecko_coin_id':address}} for address in ['a','b']]}
                if self.max_workers>1:barrier.wait(timeout=2)
                if path.startswith('/coins/'):return {'categories':['source-backed']}
                return {'data':{'attributes':{'ohlcv_list':[[1000,1,2,1,2,10]]}}}
        with patch('baglore.enrich.analyze',return_value=report):
            serial=enrich(Client(1),deepcopy(dataset));parallel=enrich(Client(4),deepcopy(dataset))
        self.assertEqual(parallel,serial)
        self.assertEqual([s['asset'] for s in parallel['enrichment']['fetched_series']],['solana:a','solana:b'])

    def test_wallet_fetch_starts_while_fomo_is_still_running(self):
        fomo_started=threading.Event();wallet_started=threading.Event();fomo_finished=threading.Event()
        pump={'profile':{'canonical_svm_wallet':'1'*32,'username':'reader'}}
        fomo={'profile':{'userHandle':'reader'}}
        class Client:
            requests=hits=0
            def _reserve_request(self):pass
        def read_pump(*args,**kwargs):
            self.assertTrue(fomo_started.wait(2));return pump
        def read_fomo(*args,**kwargs):
            fomo_started.set();self.assertTrue(wallet_started.wait(2));fomo_finished.set();return fomo
        def history(*args,**kwargs):
            self.assertFalse(fomo_finished.is_set());wallet_started.set()
            self.assertTrue(fomo_finished.wait(2));return {'history':'fresh'}
        options=generation_options({'pump':'reader','fomo':'reader'})
        with tempfile.TemporaryDirectory() as root,patch('baglore.pipeline.credentials',return_value={}), \
             patch('baglore.pipeline.SocialClient',return_value=Client()),patch('baglore.pipeline.CoinGecko',return_value=Client()), \
             patch('baglore.pipeline.coingecko_key',return_value='fixture'), \
             patch('baglore.pipeline.public_pump_profile',return_value={'userId':'fixture','username':'reader'}), \
             patch('baglore.pipeline.collect_pump',side_effect=read_pump),patch('baglore.pipeline.collect_fomo',side_effect=read_fomo), \
             patch('baglore.pipeline.fetch_dataset',side_effect=history),patch('baglore.pipeline.enrich',side_effect=lambda c,d,**kw:d):
            timing=Timeline();result=_collect(Path(root),options,lambda **kw:None,timing)
        self.assertEqual(result[0],pump);self.assertEqual(result[1],fomo)
        spans={row['stage']:row for row in timing.snapshot()['spans']}
        self.assertLess(spans['fomo']['startSeconds'],spans['wallet-history']['startSeconds'])
        self.assertGreater(spans['fomo']['endSeconds'],spans['wallet-history']['startSeconds'])


if __name__=='__main__':unittest.main()
