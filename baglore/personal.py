"""Join verified public profile stories without mixing provider P&L with the ledger."""
from copy import deepcopy
from datetime import datetime, timezone
import math
import re

from .common import stamp
from .special_editions import apply_special_editions, edition_cards


def attach_profiles(wrap, source):
    wrap = deepcopy(wrap)
    pump, fomo = source["pump"], source["fomo"]
    if pump["wallet"] != wrap["profile"]["wallet"]:
        raise ValueError("The Pump profile does not match the calculated wallet")
    wrap["profile"].update(name=source["name"], handle="@" + source["handle"], initials="A",
                           links=[{"name": "Pump · @" + pump["handle"], "url": pump["url"]},
                                  {"name": "Fomo · @" + fomo["handle"], "url": fomo["url"]}])
    wrap["stats"]["swapLabel"] = "Pump wallet swaps"
    wrap["coverage"].update(
        label="Pump wallet + public profiles",
        note="Wallet calculations cover the Pump-linked Solana wallet during the dates shown. "
             "Fomo cards use its public profile and separately labeled platform-reported position. "
             "CoinGecko returned no history for the checked Fomo addresses; this does not mean no activity. "
             "EVM trades and a combined profit total are not included.",
        source="CoinGecko indexed Pump-wallet activity, public Pump callouts and public Fomo records")
    cards = {c["id"]: c for c in wrap["cards"]}
    for key in ["cover", "summary"]:
        cards[key]["sourceLabel"] = "Pump / Fomo"
    for card in cards.values():
        card.setdefault("sourceLabel", "Pump wallet · Solana")
    cards["cover"]["description"] = "Your Pump wallet, public calls and Fomo theses, in one story."

    archive, call = pump["archive"], pump["bestCall"]
    ranking = archive.get("ranking", [])
    start, end = stamp(wrap["period"]["from"]), stamp(wrap["period"]["to"])
    ranked = {c["id"]: c["peak"] for c in ranking}
    complete = (archive.get("nextPageToken") == "" and len(ranked) == len(ranking) == archive["count"]
                and start <= archive["firstAt"] / 1000 <= archive["lastAt"] / 1000 < end)
    peak = call.get("peak")
    if (complete and call.get("authorId") == pump["id"] and isinstance(peak, (int, float))
            and math.isfinite(peak) and peak >= 1 and ranked.get(call["id"]) == peak == max(ranked.values())
            and stamp(call["peakAt"]) < end):
        cards["moment-7"] = {
            "id": "moment-7", "number": 7, "kind": "best-call", "theme": "plum",
            "title": "Your call that aged best", "description": "Your call, then the climb.",
            "token": {"asset": "solana:" + call["mint"], "label": "$" + call["symbol"].upper()},
            "values": {"peak": peak, "price": call["price"], "peakPrice": call["peakPrice"],
                       "quote": call["quote"], "at": call["at"] / 1000, "peakAt": call["peakAt"], "calls": len(ranking)},
            "sourceLabel": "Pump", "platform": "Pump",
            "receipts": [{"url": call["url"], "label": "Read your original Pump call", "at": datetime.fromtimestamp(call["at"] / 1000, timezone.utc).isoformat()},
                         {"url": archive["url"], "label": "Public callout archive"}],
            "sourceNote": "Pump reports the lifetime peak multiple for each available call. "
                          "All 24 records were returned with a terminal cursor. The peak is a historical price observation, "
                          "not a fixed-window return or your realized profit."}
        wrap["stats"]["publicCalls"] = len(ranking)
        cards["summary"]["highlights"]["bestCall"] = {"peak": peak, "token": cards["moment-7"]["token"]}

    thesis = fomo["thesis"]
    if (thesis["userId"] == fomo["id"] and thesis["wallet"] == fomo["tradingWallet"]
            and start <= stamp(thesis["commentAt"]) < end and stamp(thesis["closedAt"]) < end
            and thesis["reportedBy"] == "Fomo" and thesis.get("independentlyReconciled") is False):
        cards["fomo-thesis"] = {
            "id": "fomo-thesis", "number": None, "kind": "thesis", "theme": "lilac",
            "title": "Your Fomo thesis", "description": "The idea you put into words.",
            "token": {"asset": "solana:" + thesis["mint"], "label": "$" + thesis["symbol"].upper()},
            "values": {"quote": thesis["quote"], "reportedPnl": thesis["reportedRealizedPnlUsd"],
                       "entryPrice": thesis["reportedAvgEntryPriceUsd"], "exitPrice": thesis["reportedAvgExitPriceUsd"],
                       "at": thesis["commentAt"]},
            "sourceLabel": "Fomo", "platform": "Fomo", "sourceWallet": thesis["wallet"],
            "receipts": [{"url": thesis["url"], "label": "Fomo trade and original thesis", "at": thesis["commentAt"]}],
            "sourceNote": "The thesis and result belong to the same Fomo user and closed position. "
                          "Profit and average prices are reported by Fomo. They have not been independently reconciled "
                          "against onchain receipts, and are not added to Trenchbook’s supported wallet P&L."}

    graph = fomo["graph"]
    following = {u["id"]: u for u in graph["following"]}
    followers = {u["id"]: u for u in graph["followers"]}
    reciprocal = [followers[k] for k in followers if k in following]
    if reciprocal:
        cards["fomo-reciprocal"] = {
            "id": "fomo-reciprocal", "number": None, "kind": "reciprocal", "theme": "citron",
            "title": "Some familiar faces", "description": "Public profiles you follow that also follow you.",
            "values": {"profiles": reciprocal, "observedCount": len(reciprocal),
                       "followingReturned": len(following), "followersReturned": len(followers),
                       "reportedFollowing": graph["reportedFollowing"], "reportedFollowers": graph["reportedFollowers"],
                       "complete": len(following) == graph["reportedFollowing"] and len(followers) == graph["reportedFollowers"],
                       "observedOn": source["observedOn"]},
            "sourceLabel": "Fomo", "platform": "Fomo",
            "receipts": [{"url": graph["followingUrl"], "label": "Public following records"},
                         {"url": graph["followersUrl"], "label": "Public follower records"}],
            "sourceNote": f"Matched stable user IDs across {len(following)} returned following profiles "
                          f"and {len(followers)} returned followers. The profile reports "
                          f"{graph['reportedFollowing']} following and {graph['reportedFollowers']} followers, "
                          "so this is an observed subset, not your complete mutual count. "
                          "Reciprocal follows do not establish friendship, trading together or influence."}

    # Keep the personal story focused. All other eligible wallet moments remain selectable.
    order = ["cover", "moment-1", "moment-2", "moment-3", "moment-4", "moment-7", "fomo-thesis",
             "moment-15", "moment-17", "moment-19", "moment-23", "fomo-reciprocal", "moment-27", "summary"]
    wrap["defaultSelection"] = [key for key in order if key in cards]
    ordered = [key for key in order if key in cards and key != "summary"]
    ordered += [key for key in cards if key not in order]
    wrap["cards"] = [cards[key] for key in ordered + ["summary"]]
    evidence = []
    if "fomo-thesis" in cards and start <= stamp(thesis["closedAt"]) < end:
        c = cards["fomo-thesis"]
        evidence.append((c["token"], {**c["receipts"][0], "at": thesis["closedAt"]},
                         {"reportedPnl": c["values"]["reportedPnl"]}))
    return apply_special_editions(wrap, edition_cards(evidence, "fomo"))


def attach_backend_profiles(wrap, config, pump_source, fomo_source):
    """Use current first-party snapshots; profile identity never merges ledgers."""
    from .fomo_wrap import build_fomo_wrap
    pump_id, fomo_id = config["pump"]["id"], config["fomo"]["id"]
    profile = pump_source.get("profile", {})
    if (pump_source.get("platform") != "pump" or pump_source.get("profileId") != pump_id
            or profile.get("userId") != pump_id or profile.get("canonical_svm_wallet", profile.get("address")) != wrap["profile"]["wallet"]):
        raise ValueError("The backend Pump profile does not match the verified wallet")
    if (fomo_source.get("platform") != "fomo" or fomo_source.get("profile", {}).get("id") != fomo_id
            or fomo_source["profile"].get("userHandle") != config["fomo"]["handle"]):
        raise ValueError("The backend Fomo account does not match the verified profile")
    source = deepcopy(config)
    calls = pump_source["callouts"]
    ranking = [{"id": r["calloutId"], "peak": r.get("maxMultiplier")} for r in calls]
    eligible = [r for r in calls if type(r.get("maxMultiplier")) in (int, float) and math.isfinite(r["maxMultiplier"])]
    source["pump"]["archive"] = {"url": f"https://frontend-api-v3.pump.fun/callout/list/{pump_id}?limit=30&sortBy=TIMESTAMP&sortOrder=DESC",
        "count": len(calls), "nextPageToken": "" if pump_source["coverage"].get("calloutsComplete") else None,
        "firstAt": min((r["createdAt"] for r in calls), default=0), "lastAt": max((r["createdAt"] for r in calls), default=0), "ranking": ranking}
    # Symbols come from the existing mint-keyed metadata, never a ticker guess.
    symbols = {c["token"]["asset"].split(":",1)[1]: c["token"]["label"].lstrip("$") for c in wrap["cards"] if c.get("token")}
    old_call = config["pump"]["bestCall"]
    symbols.setdefault(old_call["mint"], old_call["symbol"])
    source["pump"]["bestCall"] = {}
    if eligible:
        best = max(eligible, key=lambda r: r["maxMultiplier"])
        mint = best.get("coinMint")
        if mint in symbols and (best.get("author") or {}).get("userId") == pump_id:
            source["pump"]["bestCall"] = {"id": best["calloutId"], "authorId": pump_id, "mint": mint,
                "symbol": symbols[mint], "at": best["createdAt"], "price": best.get("calloutPriceUsd"),
                "peakPrice": best.get("maxPriceUsd"), "peak": best["maxMultiplier"], "peakAt": best.get("maxMultiplierAt"),
                "quote": re.sub(r"https?://\S+", "", best.get("thesis") or "").strip(),
                "url": f"https://pump.fun/callouts/{mint}/{best['calloutId']}"}
    result = attach_profiles(wrap, source)
    # The legacy social fixture is a historical fallback, not a second input.
    cards = [c for c in result["cards"] if c.get("platform") != "Fomo" and c.get("values", {}).get("sourceKind") != "fomo" and c["id"] != "summary"]
    # The ranked endpoint can prefer a liked ticker-only comment over the
    # actual thesis. Prefer a substantive owned comment from fetched details.
    fomo_input = deepcopy(fomo_source)
    thesis_rows = list(fomo_source.get('topTheses', [])) + list(fomo_source.get('details', {}).values())
    unique = {}
    for row in thesis_rows:
        comment = row.get('comment') or {}
        if (row.get('userId') == fomo_id and comment.get('userId') == fomo_id
                and comment.get('tradeId') == row.get('trade', {}).get('id')):
            unique[comment['id']] = row
    fomo_input['topTheses'] = sorted(unique.values(), key=lambda row: (
        4 <= len(row['comment']['comment'].split()) <= 25,
        row['comment'].get('numLikes') or 0, len(row['comment']['comment'].split())), reverse=True)
    fomo = build_fomo_wrap(fomo_input, period=wrap["period"])
    social = [c for c in fomo["cards"] if c["id"] not in ("cover", "summary")]
    for card in social:
        if card["kind"] in ("fomo-thesis", "fomo-people"):
            card["personalIdentityRelevant"] = True
        if card['kind']=='fomo-thesis':
            card['values']['showEngagement'] = (card['values'].get('likes') or 0) > 0
    cards += social
    summary = next(c for c in result["cards"] if c["id"] == "summary")
    result["cards"] = cards + [summary]
    result["defaultSelection"] = [c["id"] for c in result["cards"]]
    result["sourceType"] = "personal"
    result["profile"]["id"] = fomo_id
    result["stats"].update(fomoPositions=fomo["stats"]["positions"], fomoTokens=fomo["stats"]["tokens"])
    result["profileSources"] = {"pump": {"profileId": pump_id, "snapshotAt": pump_source["snapshotAt"], "ingestion":pump_source["ingestion"]},
                                "fomo": {"profileId": fomo_id, "snapshotAt": fomo_source["snapshotAt"], "ingestion":fomo_source["ingestion"]}}
    result["coverage"].update(networkLabel=fomo["coverage"]["networkLabel"],
        financialNote="Pump-wallet figures are calculated gross results for the indexed Solana wallet. Fomo results are platform-reported positions and remain separately labeled; there is no combined P&L.",
        note="Wallet calculations cover the Pump-linked Solana wallet during the dates shown. Fomo cards use "
             f"{fomo['stats']['positions']} returned positions closed within that same period, across {fomo['stats']['tokens']} tokens. "
             "Fomo results are provider-reported and are not added to wallet P&L. Current public follow edges are an observed subset, not friendship, trading influence or annual growth.")
    return apply_special_editions(result)


def personal_recap_stories(cards):
    """Select source-labeled highlights; never aggregate provider and ledger P&L."""
    stories = []
    call = next((c for c in cards if c['kind'] == 'best-call'), None)
    if call:
        stories.append({'cardId':call['id'],'label':call.get('recapLabel','Best public call'),'type':'multiple','value':call['values']['peak'],
                        'token':call['token'],'source':'Pump · historical peak'})
    fomo = next((c for c in cards if c['kind'] in ('fomo-thesis','thesis') and c['values'].get('reportedPnl') is not None), None)
    if fomo:
        stories.append({'cardId':fomo['id'],'label':'Fomo thesis','type':'money','value':fomo['values']['reportedPnl'],
                        'token':fomo['token'],'source':'Fomo · reported result'})
    for kind, label, field, value_type in [('soulmate','Token soulmate','swap_transactions','count'),
                                          ('conviction','Longest hold','holding_seconds_in_period','duration'),
                                          ('breakthrough','Wallet highlight','realized_pnl_usd_gross','money')]:
        card=next((c for c in cards if c['kind']==kind),None)
        if card and len(stories)<2:
            stories.append({'cardId':card['id'],'label':label,'type':value_type,'value':card['values'][field],
                            'token':card.get('token'),'source':card.get('walletLabel','Pump wallet')+(' · before fees' if value_type=='money' else '')})
    return stories[:2]
