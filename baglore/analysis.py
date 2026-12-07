"""Card calculations: unsupported evidence produces an explicit ineligible result."""
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from statistics import median
from zoneinfo import ZoneInfo

from .common import DEFAULT_QUOTES, ZERO, dec, evidence, iso, json_safe, stamp
from .ledger import build_ledger, opening_inventory
from .normalize import normalize
from .prices import Prices

CALCULATED = [1, 2, 3, 4, 5, 6, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 26, 29, 30]


def flow_adjusted_curve(samples, flows):
    """Dollar P&L curve; deliberately not a time-weighted percentage return."""
    if not samples:
        return []
    samples = sorted(samples, key=lambda x: x["time"])
    flows = sorted(flows, key=lambda x: x["time"])
    initial, external, j, result = dec(samples[0]["equity_usd"]), ZERO, 0, []
    for sample in samples:
        while j < len(flows) and flows[j]["time"] <= sample["time"]:
            if flows[j]["time"] > samples[0]["time"]:
                external += dec(flows[j]["usd"])
            j += 1
        result.append({"time": sample["time"], "equity_usd": dec(sample["equity_usd"]),
                       "external_flows_usd": external, "pnl_usd": dec(sample["equity_usd"])-initial-external})
    return result


def reconstruct_equity(dataset, events, prices):
    coverage = dataset.get("coverage", {})
    if not all(coverage.get(k) for k in ["trades_complete", "transfers_complete", "native_flows_complete"]):
        return None
    if dataset.get("equity_samples"):
        if not coverage.get("equity_complete"):
            return None
        samples = [{"time": stamp(s["at"]), "equity_usd": dec(s["equity_usd"])} for s in dataset["equity_samples"]]
        start,end=stamp(dataset["period"]["from"]),stamp(dataset["period"]["to"])
        if not samples or min(s["time"] for s in samples)!=start or max(s["time"] for s in samples)!=end:return None
        if any(not start<=s["time"]<=end for s in samples):return None
        flows = [{"time": stamp(f["at"]), "usd": dec(f["usd"])} for f in dataset.get("external_flows", [])]
        return flow_adjusted_curve(samples, flows)
    opening, _ = opening_inventory(dataset, events)
    assets = set(opening) | {k for e in events for k in e["deltas"]}
    if not dataset.get("opening_complete") and not assets.issubset(opening):
        return None
    quantities = {k: dec(opening.get(k, {}).get("quantity", 0)) for k in assets}
    start, end = stamp(dataset["period"]["from"]), stamp(dataset["period"]["to"])
    before = [e for e in events if e["time"] < start]
    for e in before:
        for k, q in e["deltas"].items():
            quantities[k] = quantities.get(k, ZERO) + q
    selected = [e for e in events if start <= e["time"] < end]
    points = sorted({start, end, *range(((start//3600)+1)*3600, end, 3600), *[e["time"] for e in selected]})
    samples, flows, index = [], [], 0
    for at in points:
        while index < len(selected) and selected[index]["time"] <= at:
            e = selected[index]
            if e["type"] in ["transfer", "funding"]:
                flow = ZERO
                for k, q in e["deltas"].items():
                    p = e.get("prices", {}).get(k) or prices.at(k, e["time"])
                    if p is None:
                        return None
                    flow += q*p
                flows.append({"time": e["time"], "usd": flow})
            for k, q in e["deltas"].items():
                quantities[k] = quantities.get(k, ZERO) + q
            index += 1
        equity = ZERO
        for k, q in quantities.items():
            if not q:
                continue
            p = prices.at(k, at)
            if p is None or q < 0:
                return None
            equity += q*p
        samples.append({"time": at, "equity_usd": equity})
    return flow_adjusted_curve(samples, flows)


def analyze(dataset, participants=None):
    start, end = stamp(dataset["period"]["from"]), stamp(dataset["period"]["to"])
    if end <= start:
        raise ValueError("Empty or reversed period")
    events, audit = normalize(dataset)
    ledger = build_ledger(dataset, events)
    prices = Prices(dataset.get("candles", {}))
    quotes = set(dataset.get("quote_assets", DEFAULT_QUOTES))
    tz = ZoneInfo(dataset["period"].get("timezone", "UTC"))
    swaps = [e for e in events if e["type"] == "swap" and start <= e["time"] < end]
    covered = bool(dataset.get("coverage", {}).get("trades_complete"))
    metadata = dataset.get("metadata", {})
    active, token_days, buys = defaultdict(list), defaultdict(set), defaultdict(list)
    days, hours = Counter(), Counter()
    for e in swaps:
        day = datetime.fromtimestamp(e["time"], tz).date().isoformat()
        days[day] += 1
        hours[datetime.fromtimestamp(e["time"], tz).hour] += 1
        for key, q in e["deltas"].items():
            if key in quotes:
                continue
            active[key].append(e)
            token_days[key].add(day)
            if q > 0:
                buys[key].append(e)
    titles = {1:"Your token soulmate",2:"Your top five",3:"The ex you kept returning to",4:"Your longest conviction",
              5:"Your narrative home",6:"You were there early",11:"Same coin different story",12:"Your trading twin",
              13:"Your group's anthem",15:"Your breakthrough trade",16:"Your cleanest exit",17:"The one that ran after you left",
              18:"The round trip",19:"The drawdown you dodged",20:"The trade that carried the period",21:"Your comeback chapter",
              22:"Small position big chapter",23:"Your trader character",24:"Your trading eras",26:"Your most unusual day",
              27:"Your trading hours",28:"Your opening trade",29:"Your return",30:"How you changed"}
    cards = {n:{"number":n,"title":titles[n],"eligible":False,"reason":"No qualifying evidence in this covered history"} for n in [*CALCULATED,27,28]}
    def enable(n, values, receipts=(), scope=None):
        cards[n].update({"eligible":True,"reason":None,"values":values,"evidence":list(receipts),
                         "scope":scope or "Selected indexed spot history; financial figures are supported gross results"})
    def missing(n, reason):
        cards[n]["reason"] = reason
    def label(key):
        return metadata.get(key, {}).get("symbol") or key.split(":",1)[1][:8]
    ranked = sorted(active, key=lambda k:(-len(token_days[k]),-len(active[k]),k))
    if not covered:
        for n in cards:
            missing(n,"Incomplete trade backfill for the selected period")
    else:
        if ranked and len(token_days[ranked[0]]) >= 2 and len(active[ranked[0]]) >= 3:
            key=ranked[0]
            enable(1,{"asset":key,"cashtag":label(key),"active_days":len(token_days[key]),"swap_transactions":len(active[key])},
                   [evidence(e) for e in active[key][:3]])
        if len(ranked)>=5:
            enable(2,{"tokens":[{"asset":k,"cashtag":label(k),"active_days":len(token_days[k]),"swap_transactions":len(active[k]),
                                 "selection_reason":"Distinct active days, then swap transactions; not profit rank"} for k in ranked[:5]]})
        closed = [e for e in ledger["episodes"] if e["closed_by"]=="swap" and e["balance_exact"]]
        cycles=defaultdict(list)
        for e in closed:
            if start<=e["closed_at"]<end:
                cycles[e["asset"]].append(e)
        returning=[(k,es) for k,es in cycles.items() if len(es)>=2 and any(b["time"]>es[0]["closed_at"] for e in es[1:] for b in e["buys"])]
        if returning:
            k,es=max(returning,key=lambda x:len(x[1]));enable(3,{"asset":k,"full_exit_cycles":len(es)},
                [s for e in es for s in e["sales"] if s["full_exit"]])
        holdings=[e for e in ledger["episodes"] if e["balance_exact"] and e["opened_at"] is not None
                  and e["opened_at"]<end and (e["closed_at"] or end)>start]
        if holdings:
            e=max(holdings,key=lambda x:min(x["closed_at"] or end,end)-max(x["opened_at"],start))
            duration=min(e["closed_at"] or end,end)-max(e["opened_at"],start)
            if duration>=3600:
                enable(4,{"asset":e["asset"],"holding_seconds_in_period":duration,"episode_opened_at":iso(e["opened_at"]),
                          "still_open":e["closed_at"] is None},e["buys"][:1] or e["events"][:1])
        categories=Counter(); classified=0
        for e in swaps:
            labels=set()
            for k in e["deltas"]:
                m=metadata.get(k,{})
                if k not in quotes and (m.get("category_source") or m.get("taxonomy_reviewed")):
                    labels.update(m.get("categories",[]))
            if labels:classified+=1
            for c in labels:categories[c]+=1
        if categories and classified>=3 and classified/max(1,len(swaps))>=.6:
            enable(5,{"categories":sorted(categories.items(),key=lambda x:(-x[1],x[0]))[:3],"classified_transactions":classified,"total_transactions":len(swaps)})
        else:missing(5,"Reviewed or provider-sourced categories must cover at least 60% of activity and three transactions")
        early=[]
        horizon=int(dataset.get("comparison_seconds",86400))
        for key,entries in buys.items():
            fact=dataset.get("token_facts",{}).get(key,{})
            if not fact.get("source") or fact.get("kind") not in ["verified_creation","first_indexed"]:continue
            born=stamp(fact["at"])
            for e in entries:
                if not 0<=e["time"]-born<=48*3600 or e["time"]+horizon>end:continue
                p=e["prices"].get(key);w=prices.window(key,e["time"],e["time"]+horizon,e["pools"][0] if len(e["pools"])==1 else None)
                if p and w and w["high"]>=2*p:early.append((w["high"]/p,key,e,fact,w))
        if early:
            multiple,key,e,fact,w=max(early,key=lambda x:x[0]);enable(6,{"asset":key,"entry_at":iso(e["time"]),"milestone":fact,
                "later_high_multiple":multiple,"price_window":w},[evidence(e)])
        else:missing(6,"Needs evidenced creation/first-indexed time and complete subsequent price candles")
        if swaps:
            enable(27,{"timezone":str(tz),"hourly_swap_transactions":dict(sorted(hours.items())),"transaction_count":len(swaps)})
            enable(28,{"at":iso(swaps[0]["time"]),"assets":[k for k in swaps[0]["deltas"] if k not in quotes],
                       "label":"First indexed qualifying spot swap in the selected period"},[evidence(swaps[0])])
        supported=[]
        for e in ledger["episodes"]:
            sales=[s for s in e["sales"] if start<=s["time"]<end]
            if sales and all(s["realized_usd_gross"] is not None for s in sales):
                pnl=sum((s["realized_usd_gross"] for s in sales),ZERO)
                supported.append((pnl,e,sales))
        winners=[x for x in supported if x[0]>0]
        if winners:
            pnl,e,sales=max(winners,key=lambda x:x[0]);enable(15,{"asset":e["asset"],"realized_pnl_usd_gross":pnl},sales)
            if ledger["unknown_basis_disposals"]==0:
                denominator=sum((x[0] for x in winners),ZERO)
                enable(20,{"asset":e["asset"],"realized_pnl_usd_gross":pnl,"positive_realized_gains_usd":denominator,
                           "share_of_positive_gains":pnl/denominator},sales)
        if ledger["unknown_basis_disposals"]:
            missing(20,"Period contribution requires all included disposals to have supported basis")
        modest=[x for x in winners if not x[1]["opening_inherited"] and x[1]["buy_usd"]>=dec(10)
                 and x[0]>=x[1]["buy_usd"] and x[1]["buy_usd"]<=dec(dataset.get("small_position_max_usd",500))]
        if modest:
            pnl,e,sales=max(modest,key=lambda x:x[0]/x[1]["buy_usd"]);enable(22,{"asset":e["asset"],"invested_usd":e["buy_usd"],
                "realized_pnl_usd_gross":pnl,"profit_multiple_on_investment":pnl/e["buy_usd"]},sales)
        comparisons=[]
        for s in ledger["sales"]:
            if not start<=s["time"]<end or not s["full_exit"] or not s["flow_reconciled"] or not s["price_usd"] or s["time"]+horizon>end:continue
            pool=s["pools"][0] if len(s["pools"])==1 else None
            migration=dataset.get("token_facts",{}).get(s["asset"],{})
            if migration.get("migration_at"):
                moved=stamp(migration["migration_at"])
                if s["time"]<moved<s["time"]+horizon:continue
                if moved<=s["time"] and pool!=migration.get("migration_destination_pool"):continue
            w=prices.window(s["asset"],s["time"],s["time"]+horizon,pool)
            if w:comparisons.append((s,w))
        if comparisons:
            s,w=max(comparisons,key=lambda x:x[0]["price_usd"]/x[1]["high"])
            enable(16,{"asset":s["asset"],"exit_price_usd":s["price_usd"],"subsequent_high_usd":w["high"],
                       "exit_to_subsequent_high":s["price_usd"]/w["high"],"window":w},[s],"Hindsight price comparison, not guaranteed executable liquidity")
            gain=[(s,w) for s,w in comparisons if w["close"]>s["price_usd"]*dec("1.2")]
            if gain:
                s,w=max(gain,key=lambda x:x[1]["close"]/x[0]["price_usd"])
                enable(17,{"asset":s["asset"],"exit_price_usd":s["price_usd"],"later_close_usd":w["close"],
                           "hypothetical_price_change":w["close"]/s["price_usd"]-1,"window":w},[s],"Hypothetical market-price comparison after a verified full exit")
            drops=[(s,w) for s,w in comparisons if w["low"]<s["price_usd"]*dec(".8")]
            if drops:
                s,w=max(drops,key=lambda x:1-x[1]["low"]/x[0]["price_usd"])
                enable(19,{"asset":s["asset"],"post_exit_decline":1-w["low"]/s["price_usd"],"window":w},[s],"Hypothetical price decline after exit, not cash actually saved")
        for n in [16,17,19]:
            if not cards[n]["eligible"]:missing(n,"Needs a verified full exit, sale price and complete subsequent candle window; weak outcomes are omitted")
        roundtrips=[]
        for e in ledger["episodes"]:
            if not e["basis_known"] or not e["balance_exact"] or e["opened_at"] is None or not e["marks"]:continue
            a,b=max(start,e["opened_at"]),min(end,e["closed_at"] or end)
            epools={p for t in [*e["buys"],*e["sales"]] for p in t["pools"]}
            if len(epools)!=1:continue
            pool=next(iter(epools))
            series=prices.get(e["asset"],pool)
            w=prices.window(e["asset"],a,b,pool)
            if not series or not w:continue
            values=[]
            for bar in series["bars"]:
                t=bar[0]+series["interval"]
                if not a<=t<=b:continue
                marks=[m for m in e["marks"] if m["time"]<=t]
                if not marks:continue
                m=marks[-1]
                if m["cost_usd"] is None:continue
                values.append((m["realized_usd"]+m["quantity"]*bar[4]-m["cost_usd"],t))
            if values:
                peak=max(values);last=values[-1]
                if peak[0]>=dec(10) and peak[0]-last[0]>=peak[0]*dec(".5"):
                    roundtrips.append((peak[0]-last[0],e,peak,last,series["interval"]))
        if roundtrips:
            loss,e,peak,last,interval=max(roundtrips,key=lambda x:x[0]);enable(18,{"asset":e["asset"],"peak_episode_pnl_usd_gross":peak[0],
                "ending_episode_pnl_usd_gross":last[0],"given_back_usd":loss,"mark_interval_seconds":interval,
                "peak_at":iso(peak[1]),"end_at":iso(last[1])},scope="Total realized plus marked unrealized episode P&L at candle closes")
        equity=reconstruct_equity(dataset,events,prices)
        comeback=None
        if equity:
            high=equity[0];trough=equity[0]
            for point in equity[1:]:
                if point["pnl_usd"]<trough["pnl_usd"]:trough=point
                draw=high["pnl_usd"]-trough["pnl_usd"]
                if draw>=dec(10) and point["time"]>trough["time"] and point["pnl_usd"]>=high["pnl_usd"]:
                    comeback={"drawdown_usd":draw,"trough_at":iso(trough["time"]),"recovered_at":iso(point["time"]),
                              "flow_adjusted_pnl_at_recovery":point["pnl_usd"]}
                if point["pnl_usd"]>high["pnl_usd"]:high=point;trough=point
        if comeback:enable(21,comeback)
        else:missing(21,"Needs fully priced equity, complete native/external flows and a genuine recovered drawdown")
        holds=[min(e["closed_at"] or end,end)-e["opened_at"] for e in holdings if e["opened_at"]>=start]
        med_hold=Decimal(str(median(holds))) if holds else None
        facts=[];character=None
        if len(holds)>=3 and med_hold>=7*86400:
            character="Patient conviction";facts=[{"median_holding_seconds":med_hold},{"supported_holding_episodes":len(holds)}]
        elif returning and len(days)>=3:
            character="Return visitor";facts=[{"repeat_exit_cycles":max(len(x[1]) for x in returning)},{"active_days":len(days)}]
        elif len(active)>=10 and len(days)>=3:
            character="Broad explorer";facts=[{"distinct_non_quote_tokens":len(active)},{"active_days":len(days)}]
        elif ranked and len(swaps)>=5 and len(active[ranked[0]])>=len(swaps)*.5:
            character="Focused regular";facts=[{"dominant_token":ranked[0]},{"token_transactions":len(active[ranked[0]])},{"total_swap_transactions":len(swaps)}]
        if character:enable(23,{"character":character,"facts":facts})
        midpoint=(start+end)//2
        halves=[[e for e in swaps if a<=e["time"]<b] for a,b in [(start,midpoint),(midpoint,end)]]
        if all(len(h)>=5 for h in halves):
            eras=[]
            for h,(a,b) in zip(halves,[(start,midpoint),(midpoint,end)]):
                counts=Counter(k for e in h for k in e["deltas"] if k not in quotes)
                eras.append({"from":iso(a),"to":iso(b),"swap_transactions":len(h),"dominant_tokens":sorted(counts.items(),key=lambda x:(-x[1],x[0]))[:3]})
            if eras[0]["dominant_tokens"]!=eras[1]["dominant_tokens"]:enable(24,{"eras":eras,"basis":"Token activity, not inferred narratives"})
            rate1=Decimal(len(halves[0]))/Decimal(midpoint-start);rate2=Decimal(len(halves[1]))/Decimal(end-midpoint)
            if abs(rate2/rate1-1)>=dec(".25"):
                enable(30,{"early_swap_transactions":len(halves[0]),"late_swap_transactions":len(halves[1]),
                           "frequency_change":rate2/rate1-1,"early_seconds":midpoint-start,"late_seconds":end-midpoint})
        full_days=[];day=datetime.fromtimestamp(start,tz).date()
        while day<=datetime.fromtimestamp(end,tz).date():
            a=int(datetime.combine(day,datetime.min.time(),tzinfo=tz).timestamp())
            b=int(datetime.combine(day+timedelta(days=1),datetime.min.time(),tzinfo=tz).timestamp())
            if start<=a and b<=end:full_days.append(day.isoformat())
            day+=timedelta(days=1)
        full_active=[day for day in full_days if days[day]]
        if len(full_active)>=7 and len(full_days)>=14:
            counts=[days[day] for day in full_days];baseline=Decimal(str(median(counts)))
            mad=Decimal(str(median([abs(Decimal(v)-baseline) for v in counts])))
            d=max(full_days,key=lambda day:days[day]);count=days[d];score=(Decimal(count)-baseline)/max(mad,Decimal(1))
            if score>=3 and count>=baseline+3:enable(26,{"day":d,"swap_transactions":count,"median_daily_transactions":baseline,"median_absolute_deviation":mad,"score":score})
        gaps=[(b["time"]-a["time"],a,b) for a,b in zip(swaps,swaps[1:]) if b["time"]-a["time"]>=7*86400]
        if gaps:
            gap,a,b=max(gaps,key=lambda x:x[0]);enable(29,{"gap_seconds":gap,"previous_swap_at":iso(a["time"]),"return_at":iso(b["time"])},[evidence(a),evidence(b)])
    # Comparison candidates come from public trader reports, without signup or
    # permission flags. Identity and data-quality checks still define the cohort.
    others=[]
    seen_participants=set()
    used_wallets={(w["network"],w["address"]) for w in dataset["wallets"]}
    for participant in participants or []:
        report=participant.get("report",{})
        if participant["id"] in seen_participants or participant["id"]==dataset.get("subject",{}).get("id"):
            raise ValueError("Duplicate or self participant")
        seen_participants.add(participant["id"])
        peer_wallets={(w["network"],w["address"]) for w in report.get("wallets",[])}
        if not peer_wallets or peer_wallets&used_wallets:continue
        if report.get("subject",{}).get("id")==participant["id"] and report.get("period")==dataset["period"] and report.get("metrics",{}).get("trades_complete"):
            others.append(participant)
            used_wallets.update(peer_wallets)
    if covered and others:
        common=[]
        for p in others:
            for key in sorted(set(active)&set(p["report"]["metrics"]["token_activity"])):
                own=[s for s in ledger["sales"] if s["asset"]==key and s["realized_usd_gross"] is not None]
                peer=[s for s in p["report"]["ledger"]["sales"] if s["asset"]==key and s["realized_usd_gross"] is not None]
                if own and peer:
                    oe=next((e for e in ledger["episodes"] if any(s["id"]==own[-1]["id"] for s in e["sales"])),None)
                    pe=next((e for e in p["report"]["ledger"]["episodes"] if any(s["id"]==peer[-1]["id"] for s in e["sales"])),None)
                    if oe and pe and oe["buys"] and pe["buys"]:common.append((key,p,own[-1],peer[-1],oe["buys"][0],pe["buys"][0]))
        if common:
            key,p,a,b,ab,bb=common[0];enable(11,{"asset":key,"participant":p["id"],"own_entry":ab,"peer_entry":bb,"own_sale":a,"peer_sale":b},[ab,bb,a,b],"Two public trader profiles with comparable selected-period coverage")
        twins=[]
        own_hold=[s["holding_seconds"] for s in ledger["sales"] if s["holding_seconds"] is not None]
        if len(others)>=2 and own_hold:
            for p in others:
                peer=p["report"]["metrics"];shared=set(active)&set(peer["token_activity"]);union=set(active)|set(peer["token_activity"])
                ph=peer.get("median_holding_seconds")
                if len(shared)<2 or not union or ph is None:continue
                jaccard=Decimal(len(shared))/Decimal(len(union));mh=Decimal(str(median(own_hold)));ph=dec(ph)
                similarity=(jaccard+min(mh,ph)/max(mh,ph,Decimal(1)))/2
                if jaccard>=dec(".15"):twins.append((similarity,p,shared))
        if twins:
            score,p,shared=max(twins,key=lambda x:x[0]);enable(12,{"participant":p["id"],"similarity":score,"shared_assets":sorted(shared),"cohort_size":len(others)+1},scope="Closest qualifying match within the selected public-trader cohort")
        group=dataset.get("group")
        if group:
            declared=set(group["member_ids"]);available={dataset["subject"]["id"],*[p["id"] for p in others]}
            if len(declared)>=2 and declared<=available and dataset["subject"]["id"] in declared:
                memberships=Counter(set(active))
                for p in others:
                    if p["id"] in declared:memberships.update(set(p["report"]["metrics"]["token_activity"]))
                if memberships:
                    key,count=sorted(memberships.items(),key=lambda x:(-x[1],x[0]))[0]
                    if count>=2:enable(13,{"group":group["id"],"asset":key,"participants_trading_token":count,"total_group_participants":len(declared)},scope="Equal participant presence; no wallet-size weighting")
    for n in [11,12,13]:
        if not cards[n]["eligible"]:missing(n,"Needs public trader reports with distinct wallets, comparable coverage and qualifying comparison evidence")
    held=[s["holding_seconds"] for s in ledger["sales"] if s["holding_seconds"] is not None]
    result={"schema_version":1,"subject":dataset.get("subject",{}),"wallets":dataset["wallets"],"period":dataset["period"],
            "metrics":{"trades_complete":covered,"swap_transactions":len(swaps),"active_days":len(days),
                       "token_activity":{k:len(v) for k,v in active.items()},"median_holding_seconds":median(held) if held else None},
            "normalization":audit,"metadata":metadata,"events":events,"ledger":ledger,"cards":[cards[n] for n in sorted(cards)],
            "calculation_scope":"Consolidated weighted-average spot accounting, not tax accounting; unknown basis excluded"}
    return json_safe(result)
