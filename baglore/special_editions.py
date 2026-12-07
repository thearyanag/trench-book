"""Trenchbook special editions and their evidence-backed moments."""
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal

from .common import stamp

SPECIAL_EDITIONS = [
    {"id": "ansem", "ticker": "$ANSEM", "name": "The Black Bull", "chain": "solana", "address": "9cRCn9rGT8V2imeM2BaKs13yhMEais3ruM3rPvTGpump", "art": "/assets/art/tokens/ansem.png", "surface": "obsidian", "editionTag": "2026 ICON", "headline": ["YOU TRADED", "$ANSEM."], "caption": "The biggest new Solana coin of 2026."},
    {"id": "meme", "ticker": "$MEME", "name": "A Meme Coin", "chain": "robinhood", "address": "0x385f4f8ae47651ce5f58f5265395a669f8281e18", "art": "/assets/art/tokens/meme.png", "surface": "obsidian", "editionTag": "ROBINHOOD '26", "headline": ["YOU WERE", "IN $MEME."], "caption": "AMC vs. Robinhood. Nine figures in hours."},
    {"id": "cashcat", "ticker": "$CASHCAT", "name": "Cash Cat", "chain": "robinhood", "address": "0x020bfc650a365f8bb26819deaabf3e21291018b4", "art": "/assets/art/tokens/cashcat.png", "surface": "obsidian", "editionTag": "ROBINHOOD '26", "headline": ["YOU ROTATED", "FOR $CASHCAT."], "caption": "First mascot of Robinhood Chain summer."},
    {"id": "stonk", "ticker": "$STONK", "name": "StonkFun", "chain": "solana", "address": "6GmAFSYs4gk3FDao5FzzySQpPZaWsa4rUJHacpMpUNgx", "art": "/assets/art/tokens/stonk.png", "surface": "obsidian", "editionTag": "2026 ICON", "headline": ["YOU TRADED", "$STONK."], "caption": "The coin that kicked off tokenized-stock memes."},
    {"id": "cate", "ticker": "$CATE", "name": "Catecoin", "chain": "solana", "address": "Ai66LHZG9MCzg1WKdawwqduVAXpNDUuV8M3uyq5ppump", "art": "/assets/art/tokens/cate.png", "surface": "obsidian", "editionTag": "2026 ICON", "headline": ["YOU ENTERED", "THE $CATE CULT."], "caption": "Solana's flagship in the 2026 cat meta."},
    {"id": "penguin", "ticker": "$PENGUIN", "name": "Nietzschean Penguin", "chain": "solana", "address": "8Jx8AAHj86wbQgUTjGuj6GTTL5Ps3cqxKRTvpaJApump", "art": "/assets/art/tokens/penguin.png", "surface": "obsidian", "editionTag": "JAN '26", "headline": ["EMBRACE", "THE PENGUIN."], "caption": "January's nihilist candle. 8,444× from the floor."},
    {"id": "pippin", "ticker": "$PIPPIN", "name": "pippin", "chain": "solana", "address": "Dfh5DzRgSvvCFDoYc2ciTkMrbDfRKybA4SoFbPmApump", "art": "/assets/art/tokens/pippin.png", "surface": "obsidian", "editionTag": "FEB '26", "headline": ["YOU RODE", "$PIPPIN."], "caption": "Nearly a billion. The 2026 AI-agent fever dream."},
    {"id": "molt", "ticker": "$MOLT", "name": "Moltbook", "chain": "base", "address": "0xb695559b26bb2c9703ef1935c37aeae9526bab07", "art": "/assets/art/tokens/molt.png", "surface": "obsidian", "editionTag": "BASE '26", "headline": ["YOU WERE IN", "$MOLT."], "caption": "Flagship of the Base AI-agent social wave."},
    {"id": "paid", "ticker": "$PAID", "name": "UsePaid", "chain": "solana", "address": "98kfF7rmsg1QDUEoCqNE7g7M1FdrTt92TEp2CLzypump", "art": "/assets/art/tokens/paid.png", "surface": "obsidian", "editionTag": "SEP '26", "headline": ["YOU CAUGHT", "$PAID."], "caption": "Three chaotic days of X Money creator fees."},
    {"id": "trump", "ticker": "$TRUMP", "name": "Official Trump", "chain": "solana", "address": "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN", "art": "/assets/art/tokens/trump.png", "surface": "obsidian", "editionTag": "CLASSIC", "headline": ["YOU WERE", "THERE."], "caption": "Still the loudest tape on Solana in 2026."},
    {"id": "pump", "ticker": "$PUMP", "name": "Pump.fun", "chain": "solana", "address": "pumpCmXqMfrsAkQ5r49WcJnRayYRqmXz6ae8H7H9Dfn", "art": "/assets/art/tokens/pump.png", "surface": "obsidian", "editionTag": "CLASSIC", "headline": ["YOU TRADED", "THE CASINO."], "caption": "The burn, the cliff, the endless argument."},
    {"id": "fartcoin", "ticker": "$FARTCOIN", "name": "Fartcoin", "chain": "solana", "address": "9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump", "art": "/assets/art/tokens/fartcoin.png", "surface": "bone", "editionTag": "CLASSIC", "headline": ["HOT AIR.", "REAL MONEY."], "caption": "Still the cap leader of Pump.fun in 2026."},
    {"id": "whitewhale", "ticker": "$WHITEWHALE", "name": "The White Whale", "chain": "solana", "address": "a3W4qutoEJA4232T2gwZUfgYJTetr96pU4SJMwppump", "art": "/assets/art/tokens/whitewhale.png", "surface": "obsidian", "editionTag": "JAN '26", "headline": ["YOU HUNTED", "THE WHALE."], "caption": "January's biggest Solana storm."},
    {"id": "zcat", "ticker": "$ZCAT", "name": "Anonymous Cat", "chain": "solana", "address": "HcRLc9VDgjLeK154xDawfb1dmVJ98DoSqcwTHGqiDeJR", "art": "/assets/art/tokens/zcat.png", "surface": "obsidian", "editionTag": "PRIVACY '26", "headline": ["YOU TRADED", "$ZCAT."], "caption": "The trench proxy for 2026's privacy revival."},
    {"id": "binance-life", "ticker": "$币安人生", "name": "Binance Life", "chain": "bnb", "address": "0x924fa68a0fc644485b8df8abfa0a41c2e7744444", "art": "/assets/art/tokens/binance-life.png", "surface": "obsidian", "editionTag": "BNB '26", "headline": ["YOU LIVED", "BINANCE LIFE."], "caption": "The defining Chinese CT run of 2026."},
    {"id": "mihao", "ticker": "$MIHAO", "name": "ni hao cat", "chain": "solana", "address": "4CxjZyMNoF1p6eXHXHv1TWpS2X47CuUmLwtGe18spump", "art": "/assets/art/tokens/mihao.png", "surface": "obsidian", "editionTag": "NOV '26", "headline": ["NI HAO,", "TRENCHES."], "caption": "The late-year cat that woke up November."}
]

_ALIASES = {
    "solana": "solana", "sol": "solana", "1399811149": "solana",
    "base": "base", "8453": "base",
    "bnb": "bnb", "bsc": "bnb", "binance": "bnb", "bnb chain": "bnb",
    "binance smart chain": "bnb", "56": "bnb",
    "robinhood": "robinhood", "robinhood chain": "robinhood", "4663": "robinhood",
}
_BY_ASSET = {(row["chain"], row["address"]): row for row in SPECIAL_EDITIONS}


def match_special_edition(chain_or_network, address=None):
    if address is None and isinstance(chain_or_network, str) and ":" in chain_or_network:
        chain_or_network, address = chain_or_network.split(":", 1)
    chain = _ALIASES.get(str(chain_or_network).strip().lower().replace("_", " ").replace("-", " "))
    if not chain or not isinstance(address, str):
        return None
    if chain != "solana":
        address = address.lower()
    return deepcopy(_BY_ASSET.get((chain, address)))


def token_edition(token):
    if not isinstance(token, dict):
        return None
    if token.get("asset"):
        return match_special_edition(token["asset"])
    return match_special_edition(token.get("network") or token.get("chain"),
                                 token.get("address") or token.get("contractAddress") or token.get("mint"))


def edition_cards(evidence, source):
    """Group period-matched records from one source. Each record has its own receipt."""
    groups = defaultdict(list)
    for token, receipt, facts in evidence:
        edition = token_edition(token)
        if edition:
            groups[edition["id"]].append((edition, token, receipt, facts))
    for rows in groups.values():
        rows.sort(key=lambda row: stamp(row[2]["at"]))
        edition, token, _, _ = rows[0]
        values = {"firstAt": rows[0][2]["at"], "lastAt": rows[-1][2]["at"], "sourceKind": source}
        if source == "fomo":
            closed = [row for row in rows if row[2]["label"] != "Open Fomo position"]
            if closed:
                values["closedPositionCount"] = len(closed)
            if len(rows) > len(closed):
                values["openPositionCount"] = len(rows) - len(closed)
            reported = [row for row in closed if "reportedPnl" in row[3]]
            if reported:
                featured = max(reported, key=lambda row: abs(Decimal(row[3]["reportedPnl"])))
                values.update(featured[3], resultAt=featured[2]["at"], resultReceipt=featured[2])
        else:
            values["tradeCount"] = len(rows)
        yield {
            "id": f"special-edition-{source}-{edition['id']}", "kind": "special-edition",
            "theme": edition["surface"], "token": {**token, "label": edition["ticker"]},
            "specialEdition": edition, "title": " ".join(edition["headline"]),
            "description": edition["caption"], "values": values,
            "sourceLabel": ("Fomo" if source == "fomo" else "Wallet") + " · " + edition["chain"],
            "sourceNote": ("Counts of observed Fomo positions. Any result shown is for one Fomo-reported position."
                           if source == "fomo" else "Count of indexed wallet swap transactions involving this token."),
            "receipts": [row[2] for row in rows],
        }


def apply_special_editions(wrap, candidates=(), *, max_selected=None):
    cards = wrap["cards"]
    cards.extend(candidates)
    for card in cards:
        edition = token_edition(card.get("token"))
        if edition:
            card["specialEdition"] = edition
    moments = [card for card in cards if card["kind"] == "special-edition"]
    unlocked = {c["specialEdition"]["id"]: c["specialEdition"]["ticker"] for c in moments}
    wrap["specialEditionsUnlocked"] = [{"id": key, "ticker": unlocked[key]} for key in sorted(unlocked)]
    moment_ids = {c["id"] for c in moments}
    selected = [key for key in wrap["defaultSelection"] if key not in moment_ids]
    selected_ids = set(selected)
    featured = [c.get("token") for c in cards if c["id"] in selected_ids]
    summary = next((c for c in cards if c["id"] == "summary"), {})
    for item in (*summary.get("highlights", {}).values(),
                 summary.get("values", {}).get("highlight"), summary.get("values", {}).get("toughest")):
        if isinstance(item, dict):
            featured.append(item.get("token") or item)
    if moments and not any(token_edition(token) for token in featured):
        best = max(moments, key=lambda c: (
            abs(Decimal(c["values"].get("reportedPnl") or "0")),
            len(c["receipts"]),
            c["id"],
        ))
        if max_selected and len(selected) >= max_selected:
            selected.pop(-2)
        selected.insert(selected.index("summary") if "summary" in selected else len(selected), best["id"])
    wrap["defaultSelection"] = selected
    wrap["cards"] = [c for c in cards if c["id"] != "summary"] + [c for c in cards if c["id"] == "summary"]
    return wrap
