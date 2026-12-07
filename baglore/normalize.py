"""Normalize route legs and reconcile wallet-boundary token movements."""
from collections import defaultdict

from .common import SOL, ZERO, asset, dec, stamp


def _receipt_changes(receipt, owners):
    result = receipt.get("body", receipt).get("result")
    if not result or result["meta"].get("err") is not None:
        return None
    delta = defaultdict(lambda: ZERO)
    for field, sign in [("preTokenBalances", -1), ("postTokenBalances", 1)]:
        for row in result["meta"].get(field, []):
            if row.get("owner") in owners:
                amount = row["uiTokenAmount"]
                delta[asset("solana", row["mint"])] += sign * dec(amount["amount"]) / (10 ** amount["decimals"])
    return dict(delta)


def normalize(dataset):
    issues = []
    owners = {(w["network"], w["address"].lower() if w["address"].startswith("0x") else w["address"])
              for w in dataset["wallets"]}
    groups, transfer_groups = {}, {}
    seen = set()
    for entry in dataset.get("trades", []):
        row, network, wallet = entry["row"], entry["network"], entry["wallet"]
        wallet=wallet.lower() if wallet.startswith("0x") else wallet
        if (network,wallet) not in owners:raise ValueError("Trade belongs to an unselected wallet")
        a = row["attributes"]
        key = (network, wallet, row["id"])
        if key in seen:
            continue
        seen.add(key)
        group = groups.setdefault((network, a["tx_hash"]), {"rows": [], "wallets": set(), "ids": set()})
        group["wallets"].add(wallet)
        # The same log returned for two selected wallets is not two swaps.
        if row["id"] not in group["ids"]:
            group["rows"].append(a)
            group["ids"].add(row["id"])
    seen_transfers = set()
    internal_transfers = set()
    for entry in dataset.get("transfers", []):
        row, network, wallet = entry["row"], entry["network"], entry["wallet"]
        wallet=wallet.lower() if wallet.startswith("0x") else wallet
        if (network,wallet) not in owners:raise ValueError("Transfer belongs to an unselected wallet")
        key = (network, wallet, row["id"])
        if key in seen_transfers:
            continue
        seen_transfers.add(key)
        a = row["attributes"]
        group = transfer_groups.setdefault((network, a["tx_hash"]), {"flows": defaultdict(lambda: ZERO), "native": defaultdict(lambda: ZERO), "ids": [], "times": [], "internal": 0})
        group["ids"].append(row["id"])
        group["times"].append(stamp(a["block_timestamp"]))
        source, target = a["from_address"], a["to_address"]
        source = source.lower() if source.startswith("0x") else source
        target = target.lower() if target.startswith("0x") else target
        if (network, source) in owners and (network, target) in owners:
            internal_transfers.add((network, a["tx_hash"], a["token_address"], source, target, a["amount_raw"]))
            group["internal"] += 1
            continue
        if a["direction"] not in ["in", "out"]:
            raise ValueError("Unknown transfer direction")
        q = dec(a["amount_raw"]) / (10 ** int(a["decimals"]))
        bucket = "native" if network == "solana" and a["token_address"] == "11111111111111111111111111111111" else "flows"
        group[bucket][asset(network, a["token_address"])] += q * (1 if a["direction"] == "in" else -1)
    receipts = {}
    for r in dataset.get("receipts", []):
        result = r.get("body", r).get("result")
        if result:
            sig = result["transaction"]["signatures"][0]
            receipts[("solana", sig)] = r
    events, discrepancies = [], []
    for (network, tx), group in sorted(groups.items()):
        flows, gross, valued, price_weight = [defaultdict(lambda: ZERO) for _ in range(4)]
        asset_pools=defaultdict(set)
        times = set()
        for a in sorted(group["rows"],key=lambda a:(a["pool_address"],a["from_token_address"],a["to_token_address"],a["from_token_amount"],a["to_token_amount"])):
            times.add(stamp(a["block_timestamp"]))
            if a.get("is_anomalous"):
                issues.append({"kind": "anomalous_trade", "tx": tx})
            for side, sign in [("from", -1), ("to", 1)]:
                key = asset(network, a[side + "_token_address"])
                asset_pools[key].add(a["pool_address"])
                q = dec(a[side + "_token_amount"])
                if q < 0:
                    raise ValueError("Negative swap amount")
                flows[key] += sign * q
                gross[key] += q
                raw_price = a.get("price_" + side + "_in_usd")
                if raw_price is not None and dec(raw_price) > 0:
                    valued[key] += q * dec(raw_price)
                    price_weight[key] += q
        flows = {k: q for k, q in flows.items() if abs(q) > max(gross[k] * dec("1e-12"), dec("1e-40"))}
        prices = {k: valued[k] / price_weight[k] for k in valued if price_weight[k]}
        if network == "solana" and "solana:" + SOL not in prices:
            rates=[]
            for a in group["rows"]:
                for side in ["from","to"]:
                    usd=a.get("price_"+side+"_in_usd");native=a.get("price_"+side+"_in_currency_token")
                    if usd is not None and native is not None and dec(native)>0 and dec(usd)>0:
                        rates.append(dec(usd)/dec(native))
            if rates and max(rates)/min(rates)<dec("1.02"):
                prices["solana:" + SOL]=sum(rates,ZERO)/len(rates)
        trusted = len(times) == 1 and len(group["wallets"]) == 1 and not any(a.get("is_anomalous") for a in group["rows"])
        boundary = transfer_groups.get((network, tx))
        if boundary and dataset.get("coverage", {}).get("transfers_complete"):
            actual = boundary["flows"]
            # Wallet-boundary SPL movements are authoritative. Indexed pool legs
            # may omit a final route hop, and quote-token fees stay in the spend.
            # Native wrap funding and the SPL WSOL spend describe the same money;
            # never sum both representations.
            keys = (set(flows) | set(actual)) - {"solana:" + SOL}
            for k in keys:
                expected, observed = flows.get(k, ZERO), actual.get(k, ZERO)
                tolerance = max(abs(expected), abs(observed)) * dec("1e-9") + dec("1e-30")
                if abs(expected - observed) > tolerance:
                    discrepancies.append({"tx": tx, "asset": k, "route_quantity": expected, "transfer_quantity": observed})
                if observed:
                    flows[k] = observed
                else:
                    flows.pop(k, None)
            sol="solana:"+SOL
            if sol in actual and actual[sol]:
                flows[sol]=actual[sol]
        receipt = receipts.get((network, tx))
        network_fee_usd = None
        if receipt:
            exact = _receipt_changes(receipt, {w for n, w in owners if n == "solana"})
            if exact is None:
                trusted = False
            else:
                for k in set(exact) | (set(flows) - {"solana:" + SOL}):
                    if k == "solana:" + SOL:
                        continue
                    observed, expected = exact.get(k, ZERO), flows.get(k, ZERO)
                    if abs(expected-observed) > max(abs(expected), abs(observed)) * dec("1e-9") + dec("1e-30"):
                        trusted = False
                        discrepancies.append({"tx": tx, "asset": k, "route_quantity": expected, "receipt_quantity": observed})
                    if observed:
                        flows[k] = observed
                    else:
                        flows.pop(k, None)
                p = prices.get("solana:" + SOL)
                keys = receipt["body"]["result"]["transaction"]["message"]["accountKeys"]
                payer = keys[0]["pubkey"] if isinstance(keys[0], dict) else keys[0]
                if p and ("solana", payer) in owners:
                    network_fee_usd = dec(receipt["body"]["result"]["meta"]["fee"]) / dec(10**9) * p
        outflows, inflows = {k: -q for k, q in flows.items() if q < 0}, {k: q for k, q in flows.items() if q > 0}
        out_usd = sum((q * prices[k] for k, q in outflows.items() if k in prices), ZERO)
        fully_priced = bool(outflows and inflows) and all(k in prices for k in flows)
        # A basket acquisition has no verified per-asset allocation; don't invent one.
        financial = trusted and fully_priced and len(inflows) == 1 and len(outflows) == 1
        events.append({"id": network + ":" + tx, "network": network, "tx": tx, "time": min(times), "type": "swap",
                       "wallets": sorted(group["wallets"]), "deltas": flows, "prices": prices,
                       "value_usd": out_usd if fully_priced else None,
                       "proceeds_usd": sum((q*prices[k] for k,q in inflows.items()), ZERO) if fully_priced else None,
                       "financial_trusted": financial,
                       "network_fee_usd": network_fee_usd, "route_legs": len(group["rows"]),
                       "pools": sorted({a["pool_address"] for a in group["rows"]}),
                       "asset_pools": {k:sorted(v) for k,v in asset_pools.items() if k in flows},
                       "source_ids": sorted(group["ids"]), "receipt_verified": bool(receipt and trusted)})
    for (network, tx), group in transfer_groups.items():
        if (network, tx) in groups:
            continue  # Swap-boundary movements were already included, not counted as deposits.
        combined=dict(group["flows"])
        for k,q in group["native"].items():
            if k not in combined:combined[k]=q
        flows = {k: q for k, q in combined.items() if q}
        if not flows:
            continue
        events.append({"id": network + ":" + tx + ":transfer", "network": network, "tx": tx,
                       "time": min(group["times"]), "type": "transfer", "wallets": [], "deltas": flows,
                       "prices": {}, "value_usd": None, "financial_trusted": False, "network_fee_usd": None,
                       "route_legs": 0, "pools": [], "source_ids": sorted(group["ids"]), "receipt_verified": False})
    for e in dataset.get("native_events", []):
        # Native-event adapters must classify and evidence their own flows.
        events.append({**e, "deltas": {k: dec(v) for k, v in e["deltas"].items()},
                       "prices": {k: dec(v) for k, v in e.get("prices", {}).items()}})
    return sorted(events, key=lambda e: (e["time"], e["id"])), {
        "input_trade_rows": len(seen), "swap_transactions": len(groups),
        "route_legs_removed": sum(len(g["rows"]) - 1 for g in groups.values()),
        "internal_transfers_excluded": len(internal_transfers), "discrepancies": discrepancies,
        "issues": issues}
