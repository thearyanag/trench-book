"""Small, public-facing card payloads built only from eligible calculated moments."""
from copy import deepcopy
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import math
from zoneinfo import ZoneInfo

from .common import dec, iso, stamp
from .special_editions import apply_special_editions, edition_cards, match_special_edition

CARD_META = {
    1: ("soulmate", "lilac", "Your token soulmate", "The bag you kept coming back to."),
    2: ("top-five", "plum", "Your top five", "The tokens that kept showing up in your story."),
    3: ("returning", "lilac", "The ex you kept returning to", "Some bags are hard to leave behind."),
    4: ("conviction", "plum", "Your longest conviction", "Some things you gave a little more time."),
    15: ("breakthrough", "citron", "Your breakthrough trade", "A trade worth remembering."),
    16: ("clean-exit", "lilac", "Your cleanest exit", "You caught the good ending."),
    17: ("ran-after", "plum", "The one that ran after you left", "The chart had another chapter."),
    19: ("drawdown", "citron", "The drawdown you dodged", "Sometimes, timing is the whole story."),
    22: ("small-position", "plum", "Small position, big chapter", "It didn’t start with much."),
    23: ("character", "lilac", "Your trader character", "Your habits have a character of their own."),
    24: ("eras", "lilac", "Your trading eras", "Different chapters. Different familiar faces."),
    26: ("unusual-day", "citron", "Your most unusual day", "A day with a story of its own."),
    27: ("hours", "plum", "Your trading hours", "There was a rhythm to your moves."),
    28: ("opening-trade", "lilac", "Your opening trade", "Every story starts somewhere."),
    30: ("changed", "citron", "How you changed", "Same you. A different rhythm."),
}


def _finite(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError):
        return None


def token_info(asset, metadata):
    m = metadata.get(asset, {})
    address = asset.split(":", 1)[-1]
    symbol = m.get("symbol")
    return {"asset": asset, "symbol": symbol, "label": "$" + symbol.upper() if symbol else address[:6] + "…" + address[-4:],
            "name": m.get("name") or "Indexed token", "address": address, "knownSymbol": bool(symbol), **({"logoUrl": m["logoUrl"]} if m.get("logoUrl") else {})}


def period_swaps(report):
    start, end = stamp(report["period"]["from"]), stamp(report["period"]["to"])
    seen, swaps = set(), []
    for event in sorted(report["events"], key=lambda e: (e["time"], e.get("id", ""))):
        identity = (event.get("network"), event.get("tx") or event.get("id"))
        if event["type"] == "swap" and start <= event["time"] < end and identity not in seen:
            swaps.append(event)
            seen.add(identity)
    return swaps


def token_trade_days(report, asset):
    """Count acquisitions and disposals once per transaction in the report's timezone."""
    zone = ZoneInfo(report["period"].get("timezone", "UTC"))
    days = {}
    buys = sells = 0
    for event in period_swaps(report):
        delta = dec(event.get("deltas", {}).get(asset, 0))
        if not delta:
            continue
        side = "buy" if delta > 0 else "sell"
        day = datetime.fromtimestamp(event["time"], zone).date().isoformat()
        record = days.setdefault(day, {"date": day, "buys": 0, "sells": 0, "sides": []})
        record["buys" if side == "buy" else "sells"] += 1
        record["sides"].append(side)
        buys += side == "buy"
        sells += side == "sell"
    return {"buys": buys, "sells": sells, "transactions": buys + sells, "activeDays": len(days), "days": list(days.values())}


def trading_weeks(report):
    zone = ZoneInfo(report["period"].get("timezone", "UTC"))
    counts = defaultdict(int)
    for event in period_swaps(report):
        day = datetime.fromtimestamp(event["time"], zone).date()
        counts[day - timedelta(days=day.weekday())] += 1
    if not counts:
        return []
    first, last = min(counts), max(counts)
    weeks = []
    while first <= last:
        weeks.append({"date": first.isoformat(), "trades": counts[first]})
        first += timedelta(days=7)
    return weeks


def chart_points(card, dataset):
    if card["number"] not in [16, 17, 19]:
        return None
    values = card["values"]
    window = values.get("window")
    if not window:
        return None
    sale = next((e for e in card.get("evidence", []) if e.get("price_usd") is not None), {})
    initial = _finite(values.get("exit_price_usd", sale.get("price_usd")))
    if initial is None or initial <= 0:
        return None
    series = dataset.get("candles", {}).get(values["asset"], [])
    if isinstance(series, dict):
        series = [series]
    pools = sale.get("pools", [])
    series = [s for s in series if not pools or s.get("pool") in pools]
    if len(series) != 1:
        return None
    s = series[0]
    points = [{"time": int(window["requested_from"]), "value": initial, "marker": "Sold"}]
    for bar in sorted(s["bars"], key=lambda b: b[0]):
        if window["from"] <= bar[0] and bar[0] + s["interval"] <= window["to"]:
            value = _finite(bar[4])
            if value is not None:
                points.append({"time": int(bar[0] + s["interval"]), "value": value})
    return {"points": points, "interval": s["interval"], "candles": window["candles"],
            "from": window["requested_from"], "to": window["to"], "pool": s.get("pool"),
            "unit": "USD", "scope": "Full hourly candles in the observed execution pool"}


def build_wrap(report, dataset, slug, name, supplemental_metadata=None):
    metadata = {**(supplemental_metadata or {}), **report.get("metadata", {})}
    metrics = report["metrics"]
    calculated = {c["number"]: c for c in report["cards"] if c["eligible"]}
    period = report["period"]
    start = datetime.fromtimestamp(stamp(period["from"]), timezone.utc)
    end = datetime.fromtimestamp(stamp(period["to"]), timezone.utc)
    period_label = start.strftime("%b %-d") + " – " + end.strftime("%b %-d, %Y")
    wallet = report["wallets"][0]["address"]
    swaps = period_swaps(report)
    cards = [{"id": "cover", "kind": "cover", "number": 0, "theme": "plum", "title": "The opening chapter",
              "description": "Your trades. Your people. Your story.", "values": {}, "receipts": []}]
    for n in sorted(calculated):
        if n not in CARD_META:
            continue
        source = calculated[n]
        kind, theme, title, description = CARD_META[n]
        values = deepcopy(source["values"])
        key = values.get("asset")
        if n == 28:
            key = (values.get("assets") or [None])[0]
        proofs = []
        for e in source.get("evidence", []):
            tx = e.get("transaction")
            if tx and not any(p["transaction"] == tx for p in proofs):
                proofs.append({"transaction": tx, "at": e.get("at"), "network": e.get("network"),
                               "url": "https://solscan.io/tx/" + tx if e.get("network") == "solana" else None})
        model = {"id": "moment-" + str(n), "number": n, "kind": kind, "theme": theme, "title": title,
                 "description": description, "values": values, "scope": source.get("scope"),
                 "token": token_info(key, metadata) if key else None, "receipts": proofs[:5],
                 "chart": chart_points(source, dataset), "financial": n in [15, 16, 17, 19, 22]}
        if n == 2:
            model["tokens"] = [{**t, **token_info(t["asset"], metadata)} for t in values["tokens"]]
        if n == 1:
            model["tradeDays"] = token_trade_days(report, key)
        if n == 3:
            model["cycles"] = [{"openedAt": iso(e["opened_at"]) if e["opened_at"] is not None else None,
                                "closedAt": iso(e["closed_at"]),
                                "holdingSeconds": e["closed_at"] - e["opened_at"] if e["opened_at"] is not None else None}
                               for e in report["ledger"]["episodes"] if e["asset"] == key and e["closed_by"] == "swap"
                               and e["balance_exact"] and stamp(period["from"]) <= e["closed_at"] < stamp(period["to"])]
        if n == 28:
            event = next((e for e in swaps if e["tx"] == proofs[0]["transaction"]), None) if proofs else None
            if event is not None and key:
                delta = dec(event["deltas"].get(key, 0))
                model["openingTrade"] = {"side": "buy" if delta > 0 else "sell", "quantity": str(abs(delta)),
                                         "priceUsd": event.get("prices", {}).get(key) if event["financial_trusted"] else None}
        if n in [15, 22]:
            small = calculated.get(22, {}).get("values", {})
            if small.get("asset") == values.get("asset"):
                model["entrySpend"] = small["invested_usd"]
                model["profitMultiple"] = small["profit_multiple_on_investment"]
            if n == 15 and "entrySpend" not in model:
                transactions = {p["transaction"] for p in proofs}
                episodes = [e for e in report["ledger"]["episodes"] if e["asset"] == key
                            and not e["opening_inherited"] and float(e["buy_usd"]) > 0
                            and transactions and transactions.issubset({s["transaction"] for s in e["sales"]})]
                if len(episodes) == 1:
                    model["entrySpend"] = episodes[0]["buy_usd"]
        if n == 24:
            model["eras"] = [{**era, "tokens": [{**token_info(t[0], metadata), "transactions": t[1]} for t in era["dominant_tokens"]]}
                             for era in values["eras"]]
        if n == 16 and _finite(values.get("exit_to_subsequent_high")) is not None and float(values["exit_to_subsequent_high"]) > 1:
            model["description"] = "You sold above the next day’s high."
        cards.append(model)
    top = calculated.get(2, {}).get("values", {}).get("tokens", [])[:3]
    cards.append({"id": "summary", "kind": "summary", "number": 33, "theme": "citron", "title": "2026 on record",
                  "description": "Your trades. Your year on record.", "values": {}, "receipts": [],
                  "tokens": [{**t, **token_info(t["asset"], metadata)} for t in top],
                  "highlights": {"soulmate": token_info(calculated[1]["values"]["asset"], metadata) if 1 in calculated else None,
                                 "longestHoldSeconds": calculated.get(4, {}).get("values", {}).get("holding_seconds_in_period")},
                  "character": calculated.get(23, {}).get("values", {}).get("character")})
    selected = [c["id"] for c in cards]
    # Avoid making the same profitable position three separate story beats.
    if 15 in calculated and 22 in calculated and calculated[15]["values"].get("asset") == calculated[22]["values"].get("asset"):
        selected.remove("moment-22")
    if len(selected) > 12 and "moment-28" in selected:
        selected.remove("moment-28")
    model = {"id": slug, "profile": {"name": name, "handle": "@" + name, "initials": "".join(w[0] for w in name.split())[:2].upper(),
                                   "wallet": wallet, "walletShort": wallet[:4] + "…" + wallet[-4:], "publicUrl": "https://solscan.io/account/" + wallet},
            "period": {**period, "label": period_label}, "stats": {"swaps": metrics["swap_transactions"], "activeDays": metrics["active_days"],
                         "tokens": len(metrics["token_activity"]), "supportedDisposals": report["ledger"]["supported_disposals"],
                         "excludedDisposals": report["ledger"]["unknown_basis_disposals"],
                         "firstTradeAt": iso(swaps[0]["time"]) if swaps else None, "lastTradeAt": iso(swaps[-1]["time"]) if swaps else None},
            "activityWeeks": trading_weeks(report),
            "activityTimes": [e["time"] for e in report["events"] if e["type"] == "swap" and stamp(period["from"]) <= e["time"] < stamp(period["to"])],
            "cards": cards, "defaultSelection": selected,
            "coverage": {"label": "Public wallet snapshot", "source": "CoinGecko indexed Solana spot activity and finalized transaction receipts",
                         "note": "The dates shown are the covered period. Unsupported positions and unavailable moments are omitted.",
                         "financialNote": "Supported realized gains are estimates before costs not fully accounted for. Historical price comparisons are hypothetical, not executable profit.",
                         "priceNote": "Price charts use full hourly candles from the observed execution pool."}}

    # Moment 21 requires a recovered, flow-adjusted equity drawdown. Carry
    # only eligibility into the edition, never the underlying dollar amounts.
    if 21 in calculated:
        model["stats"]["recoveredDrawdown"] = True

    assets_by_tx = {
        event["tx"]: {asset for asset, delta in event.get("deltas", {}).items()
                      if match_special_edition(asset) and dec(delta)}
        for event in swaps if event.get("network") == "solana" and event.get("tx")
    }
    # Indexed swap legs can disappear when the ledger nets wallet balance deltas.
    for trade in dataset.get("trades", []):
        attrs = trade["row"]["attributes"]
        tx = attrs.get("tx_hash")
        if (tx not in assets_by_tx or trade.get("wallet") != wallet
                or trade.get("network") != "solana" or attrs.get("tx_from_address") != wallet):
            continue
        for field in ("from_token_address", "to_token_address"):
            asset = "solana:" + (attrs.get(field) or "")
            if match_special_edition(asset):
                assets_by_tx[tx].add(asset)
    evidence = (
        (token_info(asset, metadata),
         {"transaction": event["tx"], "at": iso(event["time"]),
          "url": "https://solscan.io/tx/" + event["tx"], "label": "Wallet swap transaction"}, {})
        for event in swaps for asset in sorted(assets_by_tx.get(event.get("tx"), ()))
    )
    return apply_special_editions(model, edition_cards(evidence, "wallet"))
