from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import uuid

from baglore.artwork import cache_wallet_artwork
from baglore.concurrency import RequestGate
from baglore.ingest import CoinGecko
from baglore.jobs import IngestionJobs
from baglore.library import FlowError


def model():
    return {'id':'wrap-fixture','profile':{'handle':'@fixture'},'period':{'label':'2026','timezone':'UTC'},
            'cards':[{'id':'cover','kind':'cover','values':{}},{'id':'summary','kind':'summary','values':{}}],
            'defaultSelection':['cover','summary'],'editorial':{'status':'curated'}}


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
    def read(self):return b'{}'


class CapacityTests(unittest.TestCase):
    def test_twenty_simultaneous_submissions_use_four_workers_and_stay_private(self):
        release=threading.Event();four=threading.Event();lock=threading.Lock();active=peak=0
        def generate(*args,**kwargs):
            nonlocal active,peak
            with lock:
                active+=1;peak=max(peak,active)
                if active==4:four.set()
            try:
                if not release.wait(5):raise RuntimeError('Test worker did not release')
                return {'wrapId':'wrap-fixture','wrapUrl':'/unused'}
            finally:
                with lock:active-=1
        with tempfile.TemporaryDirectory() as root,patch('baglore.pipeline.generate_wrap',side_effect=generate):
            manager=IngestionJobs(root,lambda _:model())
            try:
                def submit(i):return manager.submit_for('user_load'+str(i),{'fomo':'fixture'},str(uuid.uuid4()))
                with ThreadPoolExecutor(max_workers=20) as pool:jobs=list(pool.map(submit,range(20)))
                self.assertTrue(four.wait(2));self.assertEqual(len({j['id'] for j in jobs}),20)
                self.assertEqual(sum(j['status']=='running' for j in manager.jobs.values()),4)
                self.assertEqual(sum(j['status']=='queued' for j in manager.jobs.values()),16)
                with self.assertRaises(FlowError) as full:submit(20)
                self.assertEqual(full.exception.code,'queue-full')
                self.assertEqual(len(manager.jobs),20)
                release.set();manager.worker.shutdown(wait=True)
                self.assertEqual(peak,4)
                self.assertTrue(all(j['status']=='complete' for j in manager.jobs.values()))
                saved=[]
                for i,j in enumerate(jobs):
                    own=manager.get_for('user_load'+str(i),j['id']);saved.append(own['wrapId'])
                    self.assertEqual(len(manager.library.list('user_load'+str(i))),1)
                    with self.assertRaises(KeyError):manager.get_for('user_foreign',j['id'])
                    with self.assertRaises(KeyError):manager.library.get('user_foreign',own['wrapId'])
                self.assertEqual(len(set(saved)),20)
            finally:
                release.set();manager.worker.shutdown(wait=True)

    def test_multiple_clients_share_eight_slots_and_one_500_rpm_gate(self):
        clock=Clock();gate=RequestGate(500,8,clock.now,clock.sleep);barrier=threading.Barrier(8)
        class Opener:
            def open(_,request,timeout):
                barrier.wait(timeout=2)
                return Response()
        with tempfile.TemporaryDirectory() as root,patch('baglore.ingest.COINGECKO_GATE',gate):
            clients=[CoinGecko('fixture',Path(root)/str(i),refresh=True) for i in range(2)]
            for c in clients:c.opener=Opener()
            with ThreadPoolExecutor(max_workers=16) as pool:
                list(pool.map(lambda i:clients[i%2].get('/fixture/'+str(i)),range(16)))
        metrics=gate.metrics(trace=True)
        self.assertEqual(metrics['requests'],16);self.assertEqual(metrics['peak'],8)
        self.assertEqual(metrics['active'],0);self.assertEqual(metrics['perMinute'],500)
        self.assertEqual(sum(c.requests for c in clients),16)
        # Long-run pacing remains under 500 starts in every rolling minute.
        starts=[]
        for _ in range(601):gate.wait();starts.append(clock.now())
        self.assertTrue(all(starts[i]-starts[i-500]>=60-1e-7 for i in range(500,len(starts))))

    def test_concurrent_artwork_updates_preserve_both_manifest_entries(self):
        first=threading.Event();second=threading.Event();release=threading.Event()
        def image(item,*args):
            key,_=item
            if key=='solana:a':
                first.set()
                if not release.wait(2):raise RuntimeError('Image test did not release')
            else:second.set()
            return key,{'file':key[-1]+'.png'},None
        with tempfile.TemporaryDirectory() as root,patch('baglore.artwork.cache_one',side_effect=image):
            def cache(key):
                dataset={'metadata':{key:{'image_url':'https://assets.coingecko.com/'+key[-1]+'.png'}}}
                return cache_wallet_artwork(dataset,{'cards':[{'asset':key,'label':'$TOKEN'}]},Path(root))
            with ThreadPoolExecutor(max_workers=2) as pool:
                a=pool.submit(cache,'solana:a');self.assertTrue(first.wait(1));b=pool.submit(cache,'solana:b')
                try:self.assertFalse(second.wait(.05))
                finally:release.set()
                a.result();b.result()
            manifest=json.loads((Path(root)/'assets/tokens/manifest.json').read_text())
            self.assertEqual(set(manifest),{'solana:a','solana:b'})


if __name__=='__main__':unittest.main()
