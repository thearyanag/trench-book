"""Bounded, resumable CoinGecko ingestion. No credential values in cache or logs."""
import hashlib
import json
import math
import os
from pathlib import Path
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .common import SOL, asset, iso, stamp
from .concurrency import RequestGate, client_workers, ordered_map

# One process-wide gate also covers separate jobs/clients using the same service.
# All wrap workers share the key's verified 500 RPM and eight in-flight slots.
COINGECKO_GATE = RequestGate(per_minute=500, concurrency=8)


class FetchError(RuntimeError):
    pass


def coingecko_key(path):
    from .access import env_values
    key=os.environ.get('COINGECKO_API_KEY') or env_values(path).get('COINGECKO_API_KEY')
    if not key:raise FetchError('No CoinGecko key configured')
    return key


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class CoinGecko:
    def __init__(self, key, cache, max_requests=100, refresh=False, *, gate=None):
        if not key:
            raise FetchError("Missing CoinGecko key")
        self._key=key
        self.cache=Path(cache);self.cache.mkdir(parents=True,exist_ok=True)
        self.max_requests=max_requests;self.requests=0;self.hits=0;self.refresh=refresh
        self.max_workers=8
        self.gate=gate or COINGECKO_GATE
        self.opener=None
        self._local=threading.local()
        self._lock=threading.Lock()
        self._paths={}
        self._stopped=threading.Event()
        self.request_timings=[]
        self._origin=time.perf_counter()
        self._active=self.peak_concurrency=0

    def get(self,path,params=None):
        if not path.startswith("/") or path.startswith("//") or "?" in path or "#" in path:
            raise ValueError("Use an API path with separate query parameters")
        url="https://pro-api.coingecko.com/api/v3"+path
        if params:url+="?"+urllib.parse.urlencode(sorted(params.items()))
        with self._lock:
            guard=self._paths.setdefault(url,threading.Lock())
        with guard:
            return self._get(url,path)

    def _get(self,url,path):
        target=self.cache/(hashlib.sha256(url.encode()).hexdigest()+".json")
        if target.exists() and not self.refresh:
            cached=json.loads(target.read_text())
            if cached.get("http_status")==200:
                with self._lock:self.hits+=1
                return cached["body"]
        for attempt in range(3):
            request=urllib.request.Request(url,headers={"x-cg-pro-api-key":self._key,"Accept":"application/json","User-Agent":"Baglore-wallet-reader/1.0"})
            raw=None;status=None;retry=None
            if self.opener is None and not hasattr(self._local,'opener'):
                self._local.opener=urllib.request.build_opener(NoRedirect)
            with self.gate.slot():
                if self.gate.wait(self._stopped.is_set) is None:
                    raise FetchError('CoinGecko requested a longer cooldown; resume later')
                with self._lock:
                    if self.requests>=self.max_requests:raise FetchError("Request budget reached; resume with the same cache")
                    self.requests+=1
                    self._active+=1
                    self.peak_concurrency=max(self.peak_concurrency,self._active)
                began=time.perf_counter()
                shared_began=self.gate.request_started()
                try:
                    with (self.opener or self._local.opener).open(request,timeout=30) as response:
                        raw=response.read();status=response.status
                except urllib.error.HTTPError as error:
                    raw=error.read();status=error.code;retry=error.headers.get("Retry-After");error.close()
                    if status==429:
                        cooldown=self._retry_delay(retry,attempt)
                        self.gate.defer(cooldown)
                        if cooldown>30:self._stopped.set()
                except (urllib.error.URLError,TimeoutError,OSError):
                    pass
                finally:
                    self.gate.request_finished(shared_began,status)
                    category=('wallet-history' if path.endswith(('/trades','/transfers')) else
                              'wallet-balances' if path.endswith('/balances') else
                              'candles' if '/ohlcv/' in path else 'metadata')
                    with self._lock:
                        self._active-=1
                        self.request_timings.append({'category':category,'seconds':round(time.perf_counter()-began,6),
                                                     'startSeconds':round(began-self._origin,6),
                                                     'endSeconds':round(time.perf_counter()-self._origin,6),
                                                     'status':status,'attempt':attempt+1})
            if raw is None:
                if attempt==2:raise FetchError("CoinGecko request failed") from None
                time.sleep(2**attempt);continue
            try:body=json.loads(raw.decode().replace(self._key,"[REDACTED]"))
            except (ValueError,UnicodeError):raise FetchError("CoinGecko returned an unreadable response") from None
            if status==200:
                from .social import atomic_json
                atomic_json(target,{"url":url,"http_status":status,"body":body,"observed_at":iso(int(time.time()))})
                return body
            if status in [429,500,502,503,504] and attempt<2:
                wait=self._retry_delay(retry,attempt)
                if wait>30:raise FetchError("Provider requested a longer cooldown; resume later")
                if status!=429:time.sleep(wait)
                continue
            raise FetchError("CoinGecko HTTP "+str(status))
        raise FetchError("CoinGecko retry budget exhausted")

    @staticmethod
    def _retry_delay(value,attempt):
        if value:
            try:
                seconds=float(value)
                if math.isfinite(seconds):return max(0,seconds)
            except (TypeError,ValueError):
                from email.utils import parsedate_to_datetime
                try:return max(0,parsedate_to_datetime(value).timestamp()-time.time())
                except (ValueError,TypeError,OverflowError):pass
        return 2**(attempt+1)


def fetch_history(client,network,wallet,kind,start,end,max_pages=100):
    return _histories(client,network,wallet,[kind],start,end,max_pages)[kind]


def _histories(client,network,wallet,kinds,start,end,max_pages):
    work=[];begin=start
    while begin<end:
        stop=min(end,begin+30*86400)
        for kind in kinds:work.append((kind,begin,stop))
        begin=stop

    def window(task):
        kind,begin,stop=task
        records=[];cursor=None;seen=set();count=0
        for page in range(max_pages):
            query={"from":str(begin),"to":str(stop),"per_page":300}
            if cursor:query["cursor"]=cursor
            body=client.get(f"/onchain/networks/{network}/wallets/{wallet}/{kind}",query)
            rows=body.get("data");meta=body.get("meta")
            if not isinstance(rows,list) or not isinstance(meta,dict) or "next_cursor" not in meta:
                raise FetchError("History response has no explicit terminal-cursor contract")
            for row in rows:
                at=stamp(row["attributes"]["block_timestamp"])
                if at<begin or at>stop:raise FetchError("Provider returned a record outside its requested window")
                if at<stop:records.append({"network":network,"wallet":wallet,"row":row})
            count+=len(rows);cursor=meta["next_cursor"]
            if cursor is None:break
            if not isinstance(cursor,str) or not cursor or cursor in seen:
                raise FetchError("History cursor did not advance")
            seen.add(cursor)
        else:raise FetchError("History page cap reached; increase it and resume from cache")
        receipt={"network":network,"wallet":wallet,"kind":kind,"from":iso(begin),"to":iso(stop),"rows":count,"complete":True}
        return kind,records,receipt

    result={kind:([],[]) for kind in kinds}
    for kind,records,receipt in ordered_map(window,work,client_workers(client)):
        result[kind][0].extend(records);result[kind][1].append(receipt)
    return result


def fetch_closing(client,network,wallet):
    entries=[];expected=None;at=None
    for page in range(1,101):
        body=client.get(f"/onchain/wallets/{wallet}/balances",{"networks":network,"per_page":100,"page":page})
        a=body["data"]["attributes"];total=a["total_holdings"]
        times={n["last_updated_at"] for n in a["networks"] if n["network"]==network}
        if len(times)>1:raise FetchError("Inconsistent balance snapshot timestamps")
        current=next(iter(times),None)
        if expected is None:expected=total;at=current
        if total!=expected or at!=current:raise FetchError("Balance snapshot changed between pages; retry a fresh snapshot")
        entries+=a["balances"]
        if len(entries)>=expected:break
        if not a["balances"]:raise FetchError("Balance pagination ended before the reported holding count")
    else:raise FetchError("Balance pagination cap reached")
    if len({(x["network"],x["address"]) for x in entries})!=expected:
        raise FetchError("Balance pages have duplicates or missing holdings")
    if at is None:raise FetchError("No dated balance snapshot available")
    balances={};metadata={}
    for b in entries:
        key=asset(network,b["address"])
        from .common import dec
        q=dec(b["balance_raw"])/(10**int(b["decimals"]))
        balances[key]={"quantity":str(q+dec(balances.get(key,{}).get("quantity",0)))}
        metadata[key]={k:b.get(k) for k in ["symbol","name","decimals","coingecko_coin_id"]}
    # Snapshot state includes its observed second; report periods use exclusive ends.
    return {"complete":True,"at":iso(stamp(at)+1),"provider_observed_at":at,"balances":balances},metadata


def fetch_dataset(client,wallet,from_date,to_date="snapshot",network="solana",timezone="UTC",max_pages=100):
    if network!="solana":raise ValueError("Live ingestion is currently validated only for Solana")
    start=stamp(from_date);closing=None;metadata={}
    if to_date=="snapshot":
        closing,metadata=fetch_closing(client,network,wallet);end=stamp(closing["at"])
    else:end=stamp(to_date)
    if start>=end:raise ValueError("Empty or reversed fetch period")
    history=_histories(client,network,wallet,['trades','transfers'],start,end,max_pages)
    trades,tw=history['trades'];transfers,xw=history['transfers']
    for entry in transfers:
        a=entry["row"]["attributes"];key=asset(network,a["token_address"])
        metadata.setdefault(key,{"symbol":a.get("symbol"),"name":a.get("name"),"decimals":a.get("decimals")})
    return {"schema_version":1,"subject":{"id":wallet},"wallets":[{"network":network,"address":wallet}],
            "period":{"from":iso(start),"to":iso(end),"timezone":timezone},
            "coverage":{"trades_complete":True,"transfers_complete":True,"native_flows_complete":False,"windows":tw+xw},
            "trades":trades,"transfers":transfers,"metadata":metadata,"closing":closing or {},"candles":{},
            "opening_complete":False,"ingestion":{"network_requests":client.requests,"cache_hits":client.hits}}
