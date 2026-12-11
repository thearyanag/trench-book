"""Bounded I/O concurrency with ordered results and explicit request pacing."""
from concurrent.futures import ThreadPoolExecutor
from collections import deque
from contextlib import contextmanager
from decimal import getcontext, localcontext
import threading
import time

_path_locks={}
_path_locks_guard=threading.Lock()


def path_lock(path):
    from pathlib import Path
    key=str(Path(path).resolve())
    with _path_locks_guard:
        return _path_locks.setdefault(key,threading.RLock())


def ordered_map(function, items, workers=4):
    items = list(items)
    if len(items) < 2 or workers <= 1:
        return [function(item) for item in items]
    context = getcontext().copy()

    def run(item):
        # Decimal contexts are thread-local; financial calculations must retain
        # the caller's precision, including in a background generation worker.
        with localcontext(context):
            return function(item)

    with ThreadPoolExecutor(max_workers=min(workers, len(items)), thread_name_prefix='baglore-fetch') as pool:
        return list(pool.map(run, items))


def client_workers(client):
    workers = getattr(client, 'max_workers', 1)
    return min(8, max(1, workers)) if type(workers) is int else 1


class RequestGate:
    """Space actual request starts; retries share the same cooldown and slots."""
    def __init__(self, per_minute=300, concurrency=4, clock=time.monotonic, sleep=time.sleep):
        if per_minute <= 0 or concurrency < 1:
            raise ValueError('Use a positive rate and concurrency')
        self.per_minute = per_minute
        self.concurrency = concurrency
        self.interval = 60 / per_minute
        self.clock, self.sleep = clock, sleep
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(concurrency)
        self.next_start = self.cooldown_until = 0.0
        self._starts=deque()
        self._trace=deque(maxlen=4096)
        self._active=self._peak=self._requests=0

    @contextmanager
    def slot(self):
        with self.slots:
            yield

    def wait(self, cancelled=lambda: False):
        began = self.clock()
        while not cancelled():
            with self.lock:
                current = self.clock()
                while self._starts and self._starts[0]<=current-60:
                    self._starts.popleft()
                delay = max(self.next_start, self.cooldown_until) - current
                if len(self._starts)>=self.per_minute:
                    delay=max(delay,self._starts[0]+60-current)
                if delay <= 0:
                    self.next_start = current + self.interval
                    self._starts.append(current)
                    return self.clock() - began
            # Recheck shared cooldowns and cancellation before dispatching.
            self.sleep(min(delay, .2))
        return None

    def defer(self, seconds):
        with self.lock:
            self.cooldown_until = max(self.cooldown_until, self.clock() + seconds)

    def cooldown(self):
        with self.lock:return max(0,self.cooldown_until-self.clock())

    def request_started(self):
        with self.lock:
            self._active+=1;self._peak=max(self._peak,self._active);self._requests+=1
            return self.clock()

    def request_finished(self,began,status):
        with self.lock:
            self._active-=1
            self._trace.append({'start':began,'end':self.clock(),'status':status})

    def metrics(self,trace=False):
        with self.lock:
            result={'perMinute':self.per_minute,'slots':self.concurrency,'active':self._active,
                    'peak':self._peak,'requests':self._requests}
            if trace:result['trace']=list(self._trace)
            return result


class Timeline:
    """Overlapping spans use one monotonic clock; wall times are receipts only."""
    def __init__(self):
        from .social import now
        self.started_at = now()
        self.origin = time.perf_counter()
        self.spans = []
        self.lock = threading.Lock()

    @contextmanager
    def span(self, name):
        began = time.perf_counter()
        status = 'complete'
        try:
            yield
        except BaseException:
            status = 'failed'
            raise
        finally:
            ended = time.perf_counter()
            with self.lock:
                self.spans.append({'stage':name, 'startSeconds':round(began-self.origin, 6),
                                   'endSeconds':round(ended-self.origin, 6),
                                   'seconds':round(ended-began, 6), 'status':status})

    def snapshot(self):
        return {'startedAt':self.started_at, 'totalSeconds':round(time.perf_counter()-self.origin, 6),
                'spans':sorted(self.spans, key=lambda row:row['startSeconds'])}
