"""Consolidated weighted-average spot inventory; unknown basis never becomes zero."""
from collections import defaultdict
from copy import deepcopy

from .common import DEFAULT_QUOTES, ZERO, asset, dec, evidence, stamp


def opening_inventory(dataset, events):
    opening = deepcopy(dataset.get("opening", {}))
    derived, problems = [], []
    coverage = dataset.get("coverage", {})
    closing = dataset.get("closing", {})
    closing_balances={}
    for k,v in closing.get("balances",{}).items():
        network,address=k.split(":",1);key=asset(network,address)
        closing_balances[key]=closing_balances.get(key,ZERO)+dec(v["quantity"])
    end = stamp(dataset["period"]["to"])
    can_derive = (closing.get("complete") and closing.get("at") and stamp(closing["at"]) == end
                  and coverage.get("trades_complete") and coverage.get("transfers_complete"))
    if can_derive:
        deltas = defaultdict(lambda: ZERO)
        for e in events:
            if e["time"] >= end:
                continue
            for k, q in e["deltas"].items():
                deltas[k] += q
        for key in sorted(set(deltas) | set(closing_balances)):
            if key in opening or key in set(dataset.get("quote_assets", DEFAULT_QUOTES)):
                continue
            final = closing_balances.get(key,ZERO)
            q = final - deltas[key]
            tolerance = max(abs(final), abs(deltas[key])) * dec("1e-10") + dec("1e-30")
            if q < -tolerance:
                problems.append({"asset": key, "kind": "negative_implied_opening", "quantity": q})
                continue
            q = ZERO if abs(q) <= tolerance else q
            opening[key] = {"quantity": str(q), "cost_usd": "0" if not q else None,
                            "source": "closing_snapshot_minus_complete_flows"}
            derived.append(key)
    return opening, {"derived_opening_assets": derived, "opening_reconciliation_issues": problems}


def build_ledger(dataset, events):
    opening, audit = opening_inventory(dataset, events)
    quotes = set(dataset.get("quote_assets", DEFAULT_QUOTES))
    positions, episodes, sales, timeline, postings = {}, [], [], [], []
    def start_episode(key, at, quantity, cost, exact, inherited=False):
        e = {"asset": key, "opened_at": at, "closed_at": None, "closed_by": None,
             "opening_inherited": inherited, "balance_exact": exact, "buy_usd": ZERO,
             "realized_usd": ZERO, "basis_known": cost is not None, "buys": [], "sales": [], "marks": [],
             "events": [],
             "initial_quantity": quantity, "initial_cost_usd": cost}
        episodes.append(e)
        return e
    def position(key):
        if key not in positions:
            seed = opening.get(key)
            exact = seed is not None or bool(dataset.get("opening_complete"))
            q = dec(seed["quantity"]) if seed else ZERO
            if q < 0:
                raise ValueError("Negative opening inventory")
            cost = dec(seed["cost_usd"]) if seed and seed.get("cost_usd") is not None else (ZERO if exact and q == 0 else None)
            at = stamp(seed["acquired_at"]) if seed and seed.get("acquired_at") else None
            e = start_episode(key, at, q, cost, exact, True) if q else None
            positions[key] = {"quantity": q, "cost_usd": cost, "exact": exact, "episode": e}
        return positions[key]
    period_start, period_end = stamp(dataset["period"]["from"]), stamp(dataset["period"]["to"])
    for key in sorted(opening):
        if key not in quotes:
            position(key)
    for event in events:
        if event["time"] >= period_end:
            continue
        token_flows = {k: q for k, q in event["deltas"].items() if k not in quotes}
        for key, delta in sorted(token_flows.items(), key=lambda item: item[1]):
            p = position(key)
            before, old_cost = p["quantity"], p["cost_usd"]
            episode = p["episode"]
            if delta > 0:
                if episode is None:
                    episode = start_episode(key, event["time"] if p["exact"] else None, before, old_cost, p["exact"])
                    p["episode"] = episode
                acquisition = event["value_usd"] if event["type"] == "swap" and event["financial_trusted"] else None
                if acquisition is not None and any(q < 0 and k not in quotes for k,q in event["deltas"].items()):
                    # Asset-to-asset exchanges use one common USD transfer value on
                    # both sides; otherwise the spread is recognized twice.
                    acquisition = event.get("proceeds_usd", acquisition)
                transfer_basis = event.get("transfer_basis", {}).get(key)
                if transfer_basis is not None:
                    acquisition = dec(transfer_basis)
                if old_cost is not None and acquisition is not None:
                    p["cost_usd"] = old_cost + acquisition
                else:
                    p["cost_usd"] = None
                    episode["basis_known"] = False
                p["quantity"] += delta
                if event["type"] == "swap":
                    episode["buys"].append({**evidence(event), "time": event["time"], "quantity": delta, "cost_usd": acquisition,
                                              "price_usd": acquisition/delta if acquisition is not None else event["prices"].get(key), "pools": event.get("asset_pools",{}).get(key,event["pools"])})
                    if acquisition is not None:
                        episode["buy_usd"] += acquisition
            else:
                sold = -delta
                if episode is None:
                    episode = start_episode(key, None, before, old_cost, p["exact"], True)
                    p["episode"] = episode
                tolerance = max(before, sold) * dec("1e-10") + dec("1e-30")
                if sold > before + tolerance:
                    p["exact"] = False
                    episode["balance_exact"] = False
                    p["cost_usd"] = old_cost = None
                    episode["basis_known"] = False
                consumed = min(sold, before)
                basis = old_cost * consumed / before if old_cost is not None and before else None
                realized = None
                proceeds = event.get("proceeds_usd", event["value_usd"]) if event["type"] == "swap" and event["financial_trusted"] else None
                if event["type"] == "swap" and p["exact"] and basis is not None and proceeds is not None:
                    realized = proceeds - basis
                    episode["realized_usd"] += realized
                elif event["type"] == "swap":
                    episode["basis_known"] = False
                p["quantity"] = max(ZERO, before - sold)
                p["cost_usd"] = old_cost - basis if old_cost is not None and basis is not None else None
                full_exit = p["exact"] and p["quantity"] <= tolerance
                sale = {**evidence(event), "time": event["time"], "asset": key, "quantity": sold,
                        "proceeds_usd": proceeds, "basis_usd": basis, "realized_usd_gross": realized,
                        "price_usd": proceeds/sold if proceeds is not None else event["prices"].get(key), "full_exit": full_exit,
                        "flow_reconciled": event["financial_trusted"],
                        "pools": event.get("asset_pools",{}).get(key,event["pools"]), "holding_seconds": event["time"] - episode["opened_at"] if episode["opened_at"] is not None else None}
                if event["type"] == "swap":
                    sales.append(sale)
                    episode["sales"].append(sale)
                if full_exit:
                    p["quantity"], p["cost_usd"] = ZERO, ZERO
                    episode["closed_at"], episode["closed_by"] = event["time"], event["type"]
                    p["episode"] = None
            mark = {"time": event["time"], "quantity": p["quantity"], "cost_usd": p["cost_usd"],
                    "realized_usd": episode["realized_usd"], "exact": p["exact"], "event": event["id"]}
            episode["marks"].append(mark)
            episode["events"].append(evidence(event))
            postings.append({"asset": key, "event": event["id"], "time": event["time"], "delta": delta,
                             "quantity_after": p["quantity"], "cost_after_usd": p["cost_usd"], "exact": p["exact"]})
        timeline.append({"time": event["time"], "event": event["id"],
                         "positions": {k: {f: v[f] for f in ["quantity", "cost_usd", "exact"]} for k, v in positions.items()}})
    in_period = [s for s in sales if period_start <= s["time"] < period_end]
    known = [s for s in in_period if s["realized_usd_gross"] is not None]
    return {"positions": {k: {"quantity":v["quantity"] if v["exact"] else None,
                              "observed_quantity_estimate":v["quantity"],"cost_usd":v["cost_usd"],"exact":v["exact"]}
                           for k, v in positions.items()},
            "episodes": episodes, "sales": sales, "postings": postings, "timeline": timeline,
            "realized_pnl_usd_gross_supported": sum((s["realized_usd_gross"] for s in known), ZERO) if known or not in_period else None,
            "supported_disposals": len(known), "unknown_basis_disposals": len(in_period)-len(known),
            "fee_coverage": "gross_before_network_fees_and_unverified_costs", "opening_audit": audit}
