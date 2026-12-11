"""Fetch actual execution-pool candles and source-backed labels/categories."""
from collections import Counter
from urllib.parse import quote

from .analysis import analyze
from .common import DEFAULT_QUOTES, asset, stamp
from .ingest import FetchError
from .concurrency import client_workers, ordered_map


def enrich(client,dataset,max_assets=8):
    for entry in dataset.get("transfers",[]):
        a=entry["row"]["attributes"];key=asset(entry["network"],a["token_address"])
        dataset.setdefault("metadata",{}).setdefault(key,{"symbol":a.get("symbol"),"name":a.get("name"),"decimals":a.get("decimals")})
    report=analyze(dataset)
    activity=report["metrics"]["token_activity"]
    preferred=[]
    for c in report["cards"]:
        if c["eligible"] and c["number"] in [15,22,4]:preferred.append(c["values"]["asset"])
    preferred+=sorted(activity,key=lambda k:-activity[k])
    assets=list(dict.fromkeys(preferred))[:max_assets]
    notes=dataset.setdefault("enrichment",{"errors":[],"fetched_series":[]})
    # Batch metadata requests stay inside the documented Analyst limit (30).
    by_network={}
    for key in assets:
        network,address=key.split(":",1);by_network.setdefault(network,[]).append(address)
    def metadata(item):
        network,addresses=item
        try:
            body=client.get(f"/onchain/networks/{network}/tokens/multi/"+quote(",".join(addresses),safe=","))
            return network,body,None
        except FetchError as error:return network,None,str(error)

    for network,body,error in ordered_map(metadata,by_network.items(),client_workers(client)):
        if error:
            notes['errors'].append({'kind':'metadata','reason':error})
        else:
            for token in body.get("data",[]):
                a=token["attributes"];key=asset(network,a["address"])
                dataset["metadata"].setdefault(key,{}).update({k:a.get(k) for k in ["name","symbol","decimals","coingecko_coin_id","image_url"]})
                launch=a.get("launchpad_details") or {}
                if launch.get("completed_at") and launch.get("migrated_destination_pool_address"):
                    dataset.setdefault("token_facts",{}).setdefault(key,{}).update({
                        "migration_at":launch["completed_at"],"migration_destination_pool":launch["migrated_destination_pool_address"],
                        "migration_source":"coingecko:token-launchpad-details"})
    work=[]
    for key in assets:
        m=dataset["metadata"].get(key,{});coin=m.get("coingecko_coin_id")
        if coin:
            work.append({'kind':'categories','asset':key,'coin':coin})
        network,address=key.split(":",1)
        pools=Counter(p for s in report["ledger"]["sales"] if s["asset"]==key for p in s["pools"])
        if not pools:
            pools=Counter(p for e in report["events"] for p in e.get("asset_pools",{}).get(key,[]))
        # Fetch up to two observed execution pools without pretending they are stitched.
        for pool,_ in pools.most_common(2):
            relevant=[e["time"] for e in report["events"] if pool in e.get("asset_pools",{}).get(key,[])]
            if not relevant:continue
            work.append({'kind':'candles','asset':key,'network':network,'address':address,'pool':pool,
                         'begin':min(relevant)-3600,'before':stamp(dataset['period']['to'])-1})

    def extra(task):
        key=task['asset']
        try:
            if task['kind']=='categories':
                coin=task['coin']
                info=client.get('/coins/'+quote(coin,safe=''),{'localization':'false','tickers':'false','market_data':'false','community_data':'false','developer_data':'false'})
                return task,info.get('categories'),None
            network,address,pool=task['network'],task['address'],task['pool']
            before=task['before'];bars={};seen=set()
            # Only different pool series overlap. A series' cursor stays ordered.
            for page in range(12):
                data=client.get(f"/onchain/networks/{network}/pools/{pool}/ohlcv/hour",{"aggregate":1,"before_timestamp":before,"limit":1000,"currency":"usd","token":address,"include_empty_intervals":"true"})
                batch=data.get("data",{}).get("attributes",{}).get("ohlcv_list")
                if not isinstance(batch,list):raise FetchError("Unreadable candle response")
                if not batch:break
                bars.update({int(b[0]):b for b in batch});oldest=min(int(b[0]) for b in batch)
                if oldest<=task['begin']:break
                next_before=oldest-1
                if next_before in seen or next_before>=before:raise FetchError("Candle cursor did not advance")
                seen.add(next_before);before=next_before
            series={"token":key,"pool":pool,"interval":3600,"bars":[bars[t] for t in sorted(bars)],
                    "source":"coingecko:execution-pool-ohlcv","empty_intervals_requested":True}
            return task,series,None
        except FetchError as error:return task,None,str(error)

    # Merge on the caller thread in plan order, independent of completion order.
    for task,value,error in ordered_map(extra,work,client_workers(client)):
        key=task['asset']
        if error:
            note={'asset':key,'kind':task['kind'],'reason':error}
            if task.get('pool'):note['pool']=task['pool']
            notes['errors'].append(note)
        elif task['kind']=='categories':
            if isinstance(value,list):
                dataset['metadata'][key].update(categories=value,category_source='coingecko:/coins/'+task['coin'])
        else:
            pool=task['pool']
            existing=dataset.setdefault('candles',{}).setdefault(key,[])
            if isinstance(existing,dict):existing=[existing];dataset['candles'][key]=existing
            existing[:]=[s for s in existing if s['pool']!=pool];existing.append(value)
            notes['fetched_series'].append({'asset':key,'pool':pool,'candles':len(value['bars'])})
    notes.update(network_requests=client.requests,cache_hits=client.hits)
    return dataset
