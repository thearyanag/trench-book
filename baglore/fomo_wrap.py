"""Fomo-native stories. Provider position results never become reconciled wallet P&L."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
from zoneinfo import ZoneInfo

from .common import stamp
from .special_editions import apply_special_editions, edition_cards, token_edition

NETWORKS = {1399811149: ("solana", "Solana"), 56: ("bnb", "BNB"), 8453: ("base", "Base"),
            1: ("ethereum", "Ethereum"), 143: ("monad", "Monad"), 4663: ("robinhood", "Robinhood")}


def number(value):
    try:
        n = Decimal(str(value))
        return n if n.is_finite() else None
    except (InvalidOperation, ValueError, TypeError):
        return None


def token(trade):
    network = NETWORKS.get(trade.get("networkId"))
    if not network or not trade.get("tokenAddress"):
        return None
    address = trade["tokenAddress"]
    symbol = trade.get("tokenMetadata", {}).get("symbol")
    return {"asset": network[0] + ":" + (address.lower() if address.startswith("0x") else address),
            "label": "$" + symbol if symbol else address[:5] + "…" + address[-4:],
            "network": network[1], "publicUrl": f"https://fomo.family/tokens/{network[0]}/{address}"}


def position(row):
    trade = row["trade"]
    info = token(trade)
    if not info or not trade.get("closedAt") or not trade.get("createdAt"):
        return None
    pnl, basis = number(trade.get("realizedPnlUsd")), number(trade.get("totalCostBasis"))
    if pnl is None:
        return None
    # CLI and HTTP/job workers have separate decimal contexts. The same source
    # must produce identical ratios and editorial cache keys in every thread.
    with localcontext() as context:
        context.prec = 50
        ratio = str(pnl / basis) if basis is not None and basis > 0 else None
    return {"id": trade["id"], "token": info, "reportedPnl": str(pnl),
            "basis": str(basis) if basis is not None else None,
            "returnRatio": ratio,
            "openedAt": trade["createdAt"], "closedAt": trade["closedAt"],
            "entryPrice": trade.get("displayAvgEntryPriceUsd"), "exitPrice": trade.get("displayAvgExitPriceUsd"),
            "transfersPresent": bool(trade.get("sumTransferIn") or trade.get("sumTransferOut")),
            "wallet": trade.get("userAddress"), "url": "https://fomo.family/profile/" + row.get("userHandle", "") + "?tradeId=" + trade["id"]}


def build_fomo_wrap(source, year=2026, include_candidates=False, period=None, allow_empty=False):
    profile = source["profile"]
    if source.get("platform") != "fomo" or not source.get("coverage", {}).get("positionCursorExhausted"):
        raise ValueError("A Fomo wrap needs an exhausted position cursor")
    handle, uid = profile["userHandle"], profile["id"]
    zone = ZoneInfo(period["timezone"] if period else "Asia/Kolkata")
    start = period["from"] if period else f"{year}-01-01T00:00:00+05:30"
    bounds = [source.get("snapshotAt", source["completedAt"])]
    bounds.append(period['to'] if period else f"{year+1}-01-01T00:00:00+05:30")
    end = min(bounds, key=stamp)
    if stamp(start) >= stamp(end):
        raise ValueError("No covered Fomo period")
    public_url = "https://fomo.family/profile/" + handle
    history = {r["trade"]["id"]: r for r in source["closedPositions"]}
    # Detailed highlights can be on a network absent from the paginated archive.
    all_rows = dict(history)
    for identity, detail in source.get("details", {}).items():
        if detail.get("userId") != uid or detail.get("trade", {}).get("id") != identity:
            raise ValueError("Fomo detail owner or identity mismatch")
        if detail["trade"].get("closedAt"):
            all_rows[identity] = detail
    observed = []
    evidence = []
    for identity, row in all_rows.items():
        if row.get("userId", uid) != uid:
            raise ValueError("Fomo position owner mismatch")
        trade = row["trade"]
        info = token(trade)
        closed = trade.get("closedAt")
        transfer_only = (number(trade.get("sumSwapOpen")) == 0
                         and number(trade.get("sumSwapClosed")) == 0)
        facts = {}
        if info and closed and not transfer_only and stamp(start) <= stamp(closed) < stamp(end):
            pnl = number(trade.get("realizedPnlUsd"))
            facts = {"reportedPnl": str(pnl)} if pnl is not None else {}
            evidence.append((info, {"url": public_url + "?tradeId=" + identity,
                                    "label": "Fomo position", "at": closed}, facts))
        p = position(row)
        if p and stamp(start) <= stamp(p["closedAt"]) < stamp(end):
            p["url"] = public_url + "?tradeId=" + identity
            observed.append(p)
            if p["returnRatio"] is not None:
                facts["returnRatio"] = p["returnRatio"]
    for row in source.get("activePositions", []):
        if row.get("userId", uid) != uid:
            raise ValueError("Fomo position owner mismatch")
        trade = row["trade"]
        identity, opened = trade["id"], trade.get("createdAt")
        info = token(trade)
        if (identity not in all_rows and info and not trade.get("closedAt") and opened
                and stamp(start) <= stamp(opened) < stamp(end)
                and (number(trade.get("sumSwapOpen")) or 0) > 0):
            evidence.append((info, {"url": public_url + "?tradeId=" + identity,
                                    "label": "Open Fomo position", "at": opened}, {}))
            all_rows[identity] = row
    if not observed and not any(token_edition(info) for info, _, _ in evidence) and not allow_empty:
        raise ValueError("No closed spot positions in this period")
    history_positions = [p for p in observed if p["id"] in history]
    history_networks = sorted({p["token"]["network"] for p in history_positions})
    history_label = history_networks[0] if len(history_networks) == 1 else "spot"
    supplemental_networks = sorted({p["token"]["network"] for p in observed if p["id"] not in history})
    ranked = sorted(observed, key=lambda p: Decimal(p["reportedPnl"]), reverse=True)
    profitable = [p for p in ranked if Decimal(p["reportedPnl"]) > 0]
    losses = sorted((p for p in ranked if Decimal(p["reportedPnl"]) < 0), key=lambda p: Decimal(p["reportedPnl"]))
    month_counts = Counter(datetime.fromtimestamp(stamp(p["closedAt"]), zone).strftime("%Y-%m") for p in history_positions)
    tokens = {p["token"]["asset"] for p in history_positions}
    coverage = source["coverage"]
    note = (f"Fomo returned {len(source['closedPositions'])} closed spot positions across {coverage['closedPages']} pages "
            f"and reported {coverage['reportedClosedSpotCount']}; the {coverage['closedCountDifference']}-record discrepancy is unresolved. "
            f"This story includes {len(history_positions)} returned positions closed in {year}, plus owner-verified supplemental highlights. "
            "History on other networks and perpetuals is not complete. Position results can include purchases before the period "
            "and transfers. They are Fomo-reported realized position results, not Trenchbook ledger calculations or annual wallet profit. "
            "The profile audience and follow graph are collection-time observations, not annual growth.")
    if coverage['closedCountDifference'] == 0:
        note = note.replace('the 0-record discrepancy is unresolved', 'the returned count matches the reported total')
    if period:note=note.replace(f'closed in {year},','closed within the selected period,')
    receipt_note = "Position results are reported by Fomo and have not been independently reconciled. Rank is within the fetched records; coverage is partial."
    cards = []
    source_year=str(year)
    if period:
        first_year=datetime.fromtimestamp(stamp(start),zone).year
        last_year=datetime.fromtimestamp(stamp(end)-1,zone).year
        source_year=str(first_year) if first_year==last_year else f'{first_year}–{last_year}'

    def add(identity, kind, theme, title, description, values=None, selected=None):
        card = {"id": identity, "kind": kind, "theme": theme, "title": title, "description": description,
                "values": values or {}, "platform": "Fomo", "sourceLabel": "Fomo · " + (selected["token"]["network"] if selected else source_year),
                "sourceNote": receipt_note, "receipts": [{"url": public_url, "label": "Public Fomo profile"}]}
        if selected:
            card.update(token=selected["token"], sourceWallet=selected.get("wallet"), network=selected["token"]["network"],
                        receipts=[{"url": selected["url"], "label": "Fomo position", "at": selected["closedAt"]}])
        cards.append(card)
        return card

    add("cover", "cover", "plum", "The opening chapter", "Your Fomo story, one chapter at a time.",
        {"positions": len(history_positions), "tokens": len(tokens), "followers": profile.get("followers"), "following": profile.get("following")})
    top = profitable[:5]
    if top:
        c = add("fomo-top-five", "fomo-top-five", "plum", "Your biggest wins", "The positions that lifted your year.")
        c["outcome"] = "gain"
        c["positions"] = top
        c["receipts"] = [{"url": p["url"], "label": p["token"]["label"], "at": p["closedAt"]} for p in top]
        add("fomo-breakthrough", "fomo-position", "citron", "Your breakthrough trade", "A position worth remembering.", top[0], top[0])
    if losses:
        c = add("fomo-losses", "fomo-top-five", "lilac", "Your biggest losses", "Every story has its plot twists.")
        c["outcome"] = "loss"
        c["positions"] = losses[:5]
        c["receipts"] = [{"url": p["url"], "label": p["token"]["label"], "at": p["closedAt"]} for p in losses[:5]]
        add("fomo-toughest", "fomo-position", "lilac", "Your toughest trade", "The chapter you would rewrite.", losses[0], losses[0])
    groups = defaultdict(list)
    for p in history_positions:
        groups[p["token"]["asset"]].append(p)
    group = max(groups.values(), key=lambda rows: (len(rows), sum(Decimal(r["basis"] or "0") for r in rows)),default=[])
    if len(group) > 1:
        group.sort(key=lambda p: p["closedAt"])
        c = add("fomo-returning", "fomo-repeat", "lilac", "The token you came back to", "Different chapters. One familiar cashtag.",
                {"count": len(group), "episodes": group[-3:]}, group[0])
        c["sourceNote"] = "Counts distinct returned closed Fomo positions for the same chain and token. This is not a count of swaps or proof of full wallet exits. " + receipt_note
    thesis_rows = source.get("topTheses", [])
    for row in thesis_rows:
        comment = row.get("comment") or {}
        p = next((p for p in observed if p["id"] == row.get("trade", {}).get("id")), None)
        quote = comment.get("comment", "")
        if (p and row.get("userId") == uid and comment.get("userId") == uid and comment.get("tradeId") == p["id"]
                and stamp(start) <= stamp(comment["createdAt"]) < stamp(end) and 0 < len(quote.split()) <= 25):
            thesis = add("fomo-thesis", "fomo-thesis", "lilac", "Your Fomo thesis", "Your words. Your trade.",
                {"quote": quote, "reportedPnl": p["reportedPnl"], "likes": comment.get("numLikes"),
                 "views": comment.get("viewCount"), "at": comment["createdAt"],
                 "profiles": [{"id": uid, "handle": handle}]}, p)
            thesis["storyPosition"] = p
            thesis["values"]["returnRatio"] = p["returnRatio"]
            break
    if month_counts:
        if period:
            cursor=datetime.fromtimestamp(stamp(start),zone).replace(day=1,hour=0,minute=0,second=0,microsecond=0)
            last=datetime.fromtimestamp(stamp(end)-1,zone)
            months=[]
            while (cursor.year,cursor.month)<=(last.year,last.month):
                key=cursor.strftime('%Y-%m');months.append({'month':key,'positions':month_counts.get(key,0)})
                cursor=cursor.replace(year=cursor.year+1,month=1) if cursor.month==12 else cursor.replace(month=cursor.month+1)
        else:
            months = [{"month": f"{year}-{month:02}", "positions": month_counts.get(f"{year}-{month:02}", 0)}
                      for month in range(1, int(end[5:7]) + 1)]
        add("fomo-seasons", "fomo-seasons", "plum", "Your trading seasons", "Some chapters moved faster than others.",
            {"months": months, "busiest": max(months, key=lambda m: m["positions"]), "positions": len(history_positions)})
    graph = source.get("graph", {})
    following = {p["id"]: p for p in graph.get("following", [])}
    reciprocal = [p for p in graph.get("followers", []) if p["id"] in following and p.get("userHandle")]
    if reciprocal:
        add("fomo-reciprocal", "fomo-people", "citron", "Some familiar faces", "Public follows, in both directions.",
            {"profiles": [{"id": p["id"], "handle": p["userHandle"]} for p in reciprocal[:4]],
             "observedCount": len(reciprocal), "followingReturned": len(following), "followersReturned": len(graph.get("followers", []))})["sourceNote"] = (
                "These exact stable IDs occur in both returned lists. The lists are partial; absence proves nothing. "
                "This does not establish friendship, trading influence, a complete mutual count or when a follow began.")
    if profile.get("followers") is not None:
        add("fomo-audience", "fomo-audience", "lilac", "The people watching your story", "An audience for every chapter.",
            {"followers": profile["followers"], "following": profile.get("following"),
             "rank": profile.get("badge", {}).get("metadata", {}).get("rank"), "observedAt": source.get("snapshotAt", source["completedAt"]),
             "profiles": [{"id": uid, "handle": handle}]})["sourceNote"] = "Current profile follower/following counts and all-time leaderboard badge at collection time. Not followers gained this year or a yearly rank."
    add("summary", "summary", "citron", "2026 on record", "Your positions. Your people. Your year on record.",
        {"positions": len(history_positions), "tokens": len(tokens), "highlight": top[0] if top else None,
         "toughest": losses[0] if losses else None,
         "followers": profile.get("followers")})
    default_selection = [c["id"] for c in cards]
    if include_candidates:
        # Offer several evidenced moments to the editor, rather than preselecting
        # only the largest dollar result and the most frequent cashtag.
        for outcome, rows in [("gain", profitable[1:4]), ("loss", losses[1:4])]:
            for p in rows:
                add("fomo-" + outcome + "-" + p["id"], "fomo-position", "citron" if outcome == "gain" else "lilac",
                    "A winning chapter" if outcome == "gain" else "A tougher chapter",
                    "A position worth remembering." if outcome == "gain" else "Every story has its plot twists.", p, p)
        alternatives = sorted(groups.values(), key=lambda rows: (len(rows), sum(Decimal(r["basis"] or "0") for r in rows)), reverse=True)
        for rows in alternatives[1:4]:
            if len(rows) < 2:
                continue
            rows = sorted(rows, key=lambda p: p["closedAt"])
            c = add("fomo-returning-" + rows[0]["id"], "fomo-repeat", "lilac", "Another familiar cashtag",
                    "Different chapters. One familiar cashtag.", {"count": len(rows), "episodes": rows[-3:]}, rows[0])
            c["sourceNote"] = "Counts distinct returned closed Fomo positions, not swaps or verified wallet exits. " + receipt_note
        existing_thesis = next((c["receipts"][0]["url"] for c in cards if c["kind"] == "fomo-thesis"), None)
        extras = 0
        for row in thesis_rows:
            comment = row.get("comment") or {}
            p = next((p for p in observed if p["id"] == row.get("trade", {}).get("id")), None)
            quote = comment.get("comment", "")
            if (p and p["url"] != existing_thesis and row.get("userId") == uid and comment.get("userId") == uid
                    and comment.get("tradeId") == p["id"] and stamp(start) <= stamp(comment["createdAt"]) < stamp(end)
                    and 0 < len(quote.split()) <= 25):
                thesis = add("fomo-thesis-" + p["id"], "fomo-thesis", "lilac", "Another Fomo thesis", "Your words. Your trade.",
                    {"quote": quote, "reportedPnl": p["reportedPnl"], "likes": comment.get("numLikes"), "views": comment.get("viewCount"),
                     "at": comment["createdAt"], "profiles": [{"id": uid, "handle": handle}]}, p)
                thesis["storyPosition"] = p
                thesis["values"]["returnRatio"] = p["returnRatio"]
                extras += 1
                if extras == 3:
                    break
        cards = [c for c in cards if c["id"] != "summary"] + [c for c in cards if c["id"] == "summary"]
    label=f'{year} · so far'
    if period:
        label=datetime.fromtimestamp(stamp(start),zone).strftime('%b %-d')+' – '+datetime.fromtimestamp(stamp(end),zone).strftime('%b %-d, %Y')
    model = {"id": handle, "sourceType": "fomo", "historyLabel": history_label, "profile": {"id": uid, "name": handle, "handle": "@" + handle,
            "initials": handle[0].upper(), "publicUrl": public_url, "links": [{"name": "Fomo · @" + handle, "url": public_url}]},
            "period": {"from": start, "to": end, "timezone": period['timezone'] if period else "Asia/Kolkata", "label": label},
            "stats": {"positions": len(history_positions), "tokens": len(tokens)}, "activityTimes": [],
            "cards": cards, "defaultSelection": default_selection,
            "coverage": {"label": "Fomo public snapshot", "source": "Fomo public profile, positions, trade details and observed follows",
                         "note": note, "financialNote": receipt_note,
                         "networkLabel": ", ".join(history_networks) + " history" + (" + selected " + ", ".join(supplemental_networks) + " highlights" if supplemental_networks else ""),
                         "observedPositions": len(source["closedPositions"]), "reportedPositions": coverage["reportedClosedSpotCount"],
                         "historyComplete": coverage["closedSpotComplete"], "graphComplete": coverage["graphComplete"]}}
    return apply_special_editions(model, edition_cards(evidence, "fomo"))
