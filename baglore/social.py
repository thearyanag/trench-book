"""Read-only Pump/Fomo collection using the API contracts verified for Baglore.

HTTP credentials stay in the collector process. Browser transport is an explicit
local alternative: an operator opens each queued JSON URL in an already signed-in
browser and submits its public response. It never exports browser credentials.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener
from urllib.request import HTTPCookieProcessor
from urllib.error import HTTPError, URLError
from email.utils import parsedate_to_datetime
from contextlib import nullcontext

from .ingest import FetchError, NoRedirect
from .concurrency import RequestGate
from .access import credentials, require_access, provider_name, AccessRequired, RetryLater

ORIGINS = {"pump": "https://frontend-api-v3.pump.fun", "fomo": "https://prod-api.fomo.family"}
HTTP_ORIGINS = {"pump": "https://api.pump.fun/v1", "fomo": "https://prod-api.fomo.family"}
HANDLE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}\Z")
UUID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\Z")
# Retain the existing two-starts/second pace across concurrent app collectors.
SOCIAL_GATES={platform:RequestGate(per_minute=120,concurrency=4) for platform in ('pump','fomo')}


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".collect-", suffix=".json")
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
        from .storage import persist_file
        persist_file(path, Path(name).read_bytes())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def validate_path(platform, path):
    """A browser bridge is a bounded API reader, never a general URL proxy."""
    uid = r"[0-9a-fA-F-]{36}"
    patterns = {
        "fomo": [rf"/v2/users/userHandle/[A-Za-z0-9_.-]+", rf"/v2/users/{uid}/(?:followingPaginate|followers|topTheses|topFumbles|spotlight)",
                 r"/trades", rf"/trades/{uid}(?:/swaps)?"],
        "pump": [rf"/callout/list/{uid}", rf"/callout/{uid}/tailers", rf"/users/{uid}/callout-(?:rounds|stats)", rf"/users/{uid}"]}
    if platform not in ORIGINS or not any(re.fullmatch(p, path) for p in patterns[platform]):
        raise FetchError("Unsupported read-only social API path")


class SocialClient:
    def __init__(self, platform, cache, max_requests=100, refresh=False, headers=None, transport=None, session=None, rate_gate=None):
        if platform not in ORIGINS or max_requests < 0:
            raise ValueError("Invalid social collector configuration")
        self.platform = platform
        self.provider = "browser-web" if transport else provider_name(platform, headers or {})
        self.http_engine = "curl-http2" if self.provider == "pump-web" and any(k.lower() == "sec-fetch-mode" for k in (headers or {})) else "stdlib-http"
        self.origin = ORIGINS[platform] if transport or self.provider == "pump-web" else HTTP_ORIGINS[platform]
        self.cache, self.max_requests = Path(cache), max_requests
        self.refresh, self.headers, self.transport = refresh, headers or {}, transport
        self.session = session if platform == "fomo" and not transport else None
        self.requests = self.hits = 0
        self.receipts = []
        self.opener = build_opener(NoRedirect)
        self._next_request = 0.0
        self.rate_gate=rate_gate

    def _reserve_request(self):
        if self.requests >= self.max_requests:
            raise FetchError("Social request budget reached; resume with the same cache")
        if self.rate_gate:
            if self.rate_gate.wait(lambda:self.rate_gate.cooldown()>30) is None:
                raise RetryLater(self.provider,429,self.rate_gate.cooldown())
        else:
            delay = self._next_request - time.monotonic()
            if delay > 0:time.sleep(delay)
            self._next_request = time.monotonic() + .5
        self.requests += 1

    def _http(self, url):
        context = self.session.context(self.headers, self._reserve_request) if self.session else nullcontext((self.headers, None))
        with context as (managed_headers, jar):
            self.headers = managed_headers
            require_access(self.platform, self.headers, self.provider)
            return self._http_request(url, jar)

    def _http_request(self, url, jar):
        headers = dict(self.headers)
        headers.setdefault("Accept", "application/json")
        headers.setdefault("User-Agent", "Baglore-public-reader/1.0")
        if self.platform == "fomo":
            headers.update({"X-Supported-Chains": "1,56,143,4663,8453,1399811149", "App-Language": "en"})
        opener = build_opener(NoRedirect, HTTPCookieProcessor(jar)) if jar is not None else self.opener
        for attempt in range(3):
            self._reserve_request()
            try:
                if self.http_engine == "curl-http2":
                    from .pump_http import request
                    raw = request(url, headers, self.cache)
                else:
                    with opener.open(Request(url, headers=headers), timeout=30) as response:
                        raw = response.read(8_000_001)
                if len(raw) > 8_000_000:
                    raise FetchError("Social response exceeds the size limit")
                return json.loads(raw)
            except HTTPError as error:
                error.close()
                if error.code in (401, 403, 431):
                    raise AccessRequired(self.provider, "PROVIDER_ACCESS_REJECTED",
                                         f"{self.provider} rejected server access (HTTP {error.code}); check the issued credential and its scopes", error.code) from None
                if error.code in (429, 503):
                    retry = error.headers.get("Retry-After", "5")
                    try:
                        wait = float(retry)
                    except ValueError:
                        try:
                            wait = parsedate_to_datetime(retry).timestamp() - time.time()
                        except (ValueError, TypeError):
                            wait = 5
                    wait = max(1, wait) if 0 <= wait < float("inf") else 5
                    if self.rate_gate:self.rate_gate.defer(wait)
                    if wait > 30 or attempt == 2:
                        raise RetryLater(self.provider, error.code, wait) from None
                    time.sleep(wait)
                    continue
                raise FetchError(f"{self.provider} HTTP {error.code}") from None
            except (URLError, TimeoutError, ValueError):
                raise FetchError(f"{self.provider} returned an unavailable or invalid JSON response") from None
        raise FetchError("Social retry budget exhausted")

    def get(self, path, params=None):
        validate_path(self.platform, path)
        url = self.origin + path + ("?" + urlencode(sorted(params.items())) if params else "")
        cache_identity = url + ("\0" + self.provider if not self.transport else "")
        target = self.cache / (hashlib.sha256(cache_identity.encode()).hexdigest() + ".json")
        if target.exists() and not self.refresh:
            cached = json.loads(target.read_text())
            if cached.get("url") == url and cached.get("httpStatus") == 200:
                self.hits += 1
                self.receipts.append({"url": url, "fetchedAt": cached["fetchedAt"], "cached": True})
                return cached["body"]
        if self.requests >= self.max_requests:
            raise FetchError("Social request budget reached; resume with the same cache")
        fetched = now()
        if self.transport:
            self.requests += 1
            body = self.transport(url)
        else:
            body = self._http(url)
        if not isinstance(body, (dict, list)):
            raise FetchError("Social API response must be a JSON object or list")
        if self.platform == "fomo" and (not isinstance(body, dict) or body.get("success") is not True or body.get("statusCode") != 200):
            raise FetchError("Fomo did not return a successful API envelope; cached data was not changed")
        if isinstance(body, dict) and (body.get("error") or body.get("statusCode", 200) >= 400):
            raise FetchError("Social API returned an error; cached data was not changed")
        atomic_json(target, {"url": url, "provider": self.provider, "fetchedAt": fetched, "httpStatus": 200, "body": body})
        self.receipts.append({"url": url, "fetchedAt": fetched, "cached": False})
        return body


def fomo_data(client, path, params=None):
    body = client.get(path, params)
    if not isinstance(body, dict) or body.get("success") is not True or body.get("statusCode") != 200 or "responseObject" not in body:
        raise FetchError("Invalid Fomo API envelope")
    return body["responseObject"]


def trade_id(row):
    return row.get("trade", {}).get("id") if isinstance(row, dict) else None


def collect_fomo(client, handle, max_pages=200, detail_count=8, graph=True, extra_trade_ids=()):
    if not HANDLE.fullmatch(handle) or max_pages < 1 or not 0 <= detail_count <= 30:
        raise ValueError("Invalid Fomo collection options")
    started = now()
    if any(not UUID.fullmatch(identity) for identity in extra_trade_ids):
        raise ValueError("Supplemental trade IDs must be verified Fomo UUIDs")
    profile = fomo_data(client, "/v2/users/userHandle/" + quote(handle, safe=""))
    if not isinstance(profile, dict) or profile.get("userHandle", "").casefold() != handle.casefold() or not UUID.fullmatch(profile.get("id", "")):
        raise FetchError("Fomo returned a different or invalid profile")
    if profile.get("private") is True:
        raise FetchError("This Fomo profile is private; public-profile collection stopped")
    uid = profile["id"]
    spotlight = fomo_data(client, f"/v2/users/{uid}/spotlight")
    if not isinstance(spotlight, dict):
        raise FetchError("Fomo spotlight has an unexpected shape")
    closed, active, seen, cursor, expected, pages = {}, {}, set(), None, None, 0
    for _ in range(max_pages):
        query = {"userId": uid, "orderBy": "closedAt", "tradeType": "spot"}
        if cursor:
            query["lastTradeId"] = cursor
        page = fomo_data(client, "/trades", query)
        if (not isinstance(page, dict) or type(page.get("hasNextPage")) is not bool
                or not isinstance(page.get("closedTrades"), list) or not isinstance(page.get("activeTrades"), list)
                or type(page.get("closedCount")) is not int):
            raise FetchError("Fomo position page has no verified pagination contract")
        if expected is None:
            expected = page["closedCount"]
            active = {trade_id(row): row for row in page["activeTrades"]}
            if None in active or len(active) != len(page["activeTrades"]):
                raise FetchError("Fomo active position identities are missing or duplicated")
        elif expected != page["closedCount"]:
            raise FetchError("Fomo closed-position count changed while paging; rerun with --refresh")
        for row in page["closedTrades"]:
            identity = trade_id(row)
            if not identity or not row["trade"].get("closedAt") or row.get("type") != "spot" or row.get("userId", uid) != uid:
                raise FetchError("Fomo returned an invalid closed spot position or different owner")
            closed.setdefault(identity, row)
        pages += 1
        if not page["hasNextPage"]:
            break
        next_id = trade_id(page["closedTrades"][-1]) if page["closedTrades"] else None
        if not next_id or next_id in seen:
            raise FetchError("Fomo position cursor did not advance")
        seen.add(next_id)
        cursor = next_id
    else:
        raise FetchError("Fomo position page cap reached; resume from cache with a larger cap")
    top = fomo_data(client, f"/v2/users/{uid}/topTheses")
    fumbles = fomo_data(client, f"/v2/users/{uid}/topFumbles")
    # The shipped API returns an array for topTheses and one position (or null) for topFumbles.
    if fumbles is None:
        fumbles = []
    elif isinstance(fumbles, dict) and trade_id(fumbles):
        fumbles = [fumbles]
    if not isinstance(top, list) or not isinstance(fumbles, list):
        raise FetchError("Fomo highlights have an unexpected shape")
    ranked = sorted(closed.values(), key=lambda r: float(r["trade"].get("realizedPnlUsd") or 0), reverse=True)
    # Fetch the real swaps/transfers for standout positions; don't fabricate per-trade timing from position dates.
    highlights = spotlight.get("bestTrades", [])
    candidates = list(extra_trade_ids) + [r.get("tradeId") or trade_id(r) for r in highlights]
    candidates += [trade_id(r) for r in top + ranked[:detail_count] if trade_id(r)]
    details = {}
    for identity in dict.fromkeys(c for c in candidates if c):
        if len(details) >= detail_count:
            break
        detail = fomo_data(client, "/trades/" + identity)
        if not isinstance(detail, dict) or trade_id(detail) != identity or detail.get("userId", uid) != uid:
            raise FetchError("Fomo trade detail identity or owner does not match")
        details[identity] = detail
    edges = {"following": [], "followers": [], "followingComplete": False, "followersComplete": False}
    if graph:
        following, graph_cursor, graph_seen = {}, None, set()
        for _ in range(max_pages):
            page = fomo_data(client, f"/v2/users/{uid}/followingPaginate", {"lastId": graph_cursor} if graph_cursor else None)
            if isinstance(page, dict):
                page = page.get("users")
            if not isinstance(page, list):
                raise FetchError("Fomo following response is not a list")
            if not page:
                break
            for person in page:
                if not isinstance(person, dict) or not person.get("id"):
                    raise FetchError("Fomo following identity is missing")
                following.setdefault(person["id"], person)
            next_id = page[-1]["id"]
            if next_id in graph_seen:
                raise FetchError("Fomo following cursor did not advance")
            graph_seen.add(next_id)
            graph_cursor = next_id
        else:
            raise FetchError("Fomo following page cap reached")
        followers = fomo_data(client, f"/v2/users/{uid}/followers")
        if isinstance(followers, dict):
            followers = followers.get("users")
        if not isinstance(followers, list) or any(not isinstance(p, dict) or not p.get("id") for p in followers):
            raise FetchError("Fomo followers response has an unexpected shape")
        edges.update(following=list(following.values()), followers=list({p["id"]: p for p in followers}.values()))
        edges["followingComplete"] = len(edges["following"]) == profile.get("following")
        edges["followersComplete"] = len(edges["followers"]) == profile.get("followers")
    return {"schemaVersion": 1, "platform": "fomo", "startedAt": started, "completedAt": now(),
            "snapshotAt": max((r["fetchedAt"] for r in client.receipts), default=started),
            "profile": profile, "closedPositions": list(closed.values()), "activePositions": list(active.values()),
            "topTheses": top, "topFumbles": fumbles, "spotlight": spotlight, "details": details, "graph": edges,
            "coverage": {"closedSpotComplete": len(closed) == expected, "positionCursorExhausted": True,
                         "reportedClosedSpotCount": expected, "observedClosedSpotCount": len(closed),
                         "closedCountDifference": expected - len(closed), "closedPages": pages,
                         "swapDetailsComplete": len(details) == len(closed) + len(active), "perpetualsIncluded": False,
                         "graphComplete": edges["followingComplete"] and edges["followersComplete"],
                         "historyNetworkIds": sorted({r["trade"]["networkId"] for r in closed.values()}),
                         "detailNetworkIds": sorted({r["trade"]["networkId"] for r in details.values()}),
                         "crossChainHistoryComplete": False,
                         "atomicSnapshot": False, "reportedPnlIndependentlyReconciled": False},
            "ingestion": {"requests": client.requests, "cacheHits": client.hits, "transport": "browser-assisted" if client.transport else "http",
                          "provider": getattr(client, "provider", "fomo-direct"), "freshRead": client.requests > 0,
                          "sessionRenewals": getattr(getattr(client, "session", None), "renewals", 0)},
            "supplementalTradeIds": list(extra_trade_ids), "receipts": client.receipts}


def collect_pump(client, uid, max_pages=100, tailer_calls=5):
    if not UUID.fullmatch(uid) or max_pages < 1 or not 0 <= tailer_calls <= 100:
        raise ValueError("Pump collection needs a verified profile UUID and bounded page options")
    started, calls, token, seen, pages = now(), {}, None, set(), 0
    profile = client.get(f"/users/{uid}")
    if not isinstance(profile, dict) or profile.get("userId") != uid:
        raise FetchError("Pump returned a different or invalid profile")
    wallet_key = lambda value: value.lower() if value.startswith("0x") else value
    profile_wallets = {wallet_key(value) for key in ["address", "canonical_svm_wallet", "canonical_evm_wallet"]
                       if isinstance(value := profile.get(key), str)}
    callout_wallets_outside_profile = set()
    for _ in range(max_pages):
        query = {"limit": 30, "sortBy": "TIMESTAMP", "sortOrder": "DESC"}
        if token:
            query["pageToken"] = token
        page = client.get(f"/callout/list/{uid}", query)
        if not isinstance(page, dict) or not isinstance(page.get("callouts"), list) or "nextPageToken" not in page:
            raise FetchError("Pump callouts have no verified cursor contract")
        for row in page["callouts"]:
            if not row.get("calloutId"):
                raise FetchError("Pump callout identity is missing")
            # Pump's userId is the caller's wallet; author.userId/user_uuid are profile UUIDs.
            author = row.get("author", {}).get("userId") or row.get("user_uuid")
            if author != uid:
                raise FetchError("Pump callout author does not match the requested profile")
            if row.get("userId") and wallet_key(row["userId"]) not in profile_wallets:
                # Posts are attributed by author UUID. Other-chain or historical
                # wallet fields are recorded, never silently merged into a ledger.
                callout_wallets_outside_profile.add((row.get("chain"), row["userId"]))
            calls.setdefault(row["calloutId"], row)
        pages += 1
        token = page["nextPageToken"]
        if token == "":
            break
        if not isinstance(token, str) or not token or token in seen:
            raise FetchError("Pump callout cursor did not advance")
        seen.add(token)
    else:
        raise FetchError("Pump callout page cap reached")
    rounds, before, seen = {}, None, set()
    for _ in range(max_pages):
        query = {"limit": 100}
        if before:
            query["before"] = before
        page = client.get(f"/users/{uid}/callout-rounds", query)
        if not isinstance(page, dict) or not isinstance(page.get("rounds"), list) or "nextBefore" not in page:
            raise FetchError("Pump rounds have no verified cursor contract")
        for row in page["rounds"]:
            if not row.get("roundDate"):
                raise FetchError("Pump round date is missing")
            rounds.setdefault(row["roundDate"], row)
        before = page["nextBefore"]
        if before is None:
            break
        if not isinstance(before, str) or not before or before in seen:
            raise FetchError("Pump rounds cursor did not advance")
        seen.add(before)
    else:
        raise FetchError("Pump rounds page cap reached")
    stats = client.get(f"/users/{uid}/callout-stats")
    if not isinstance(stats, dict):
        raise FetchError("Pump statistics have an unexpected shape")
    tails = {}
    tracked = [r for r in calls.values() if isinstance(r.get("tailBuyers"), (int, float)) and r["tailBuyers"] > 0]
    for call in sorted(tracked, key=lambda r: r["tailBuyers"], reverse=True)[:tailer_calls]:
        identity, offset, rows = call["calloutId"], 0, {}
        for _ in range(min(max_pages, 101)):
            page = client.get(f"/callout/{identity}/tailers", {"limit": 100, "offset": offset})
            if not isinstance(page, dict) or not isinstance(page.get("tailers"), list) or type(page.get("hasMore")) is not bool:
                raise FetchError("Pump tailers have no verified pagination contract")
            for row in page["tailers"]:
                wallet, chain = row.get("walletAddress"), row.get("chainId")
                if not wallet or chain is None:
                    raise FetchError("Pump tailer wallet and chain identity are required")
                rows.setdefault((wallet, chain), row)
            if not page["hasMore"]:
                break
            if not page["tailers"] or offset + 100 > 10000:
                raise FetchError("Pump tailer pagination is incomplete or exceeds the verified offset limit")
            offset += 100
        else:
            raise FetchError("Pump tailer page cap reached")
        tails[identity] = {"rows": list(rows.values()), "cursorExhausted": True,
                           "reportedWalletCount": call["tailBuyers"], "complete": len(rows) == call["tailBuyers"]}
    return {"schemaVersion": 1, "platform": "pump", "profileId": uid, "startedAt": started, "completedAt": now(),
            "snapshotAt": max((r["fetchedAt"] for r in client.receipts), default=started),
            "profile": profile, "callouts": list(calls.values()), "rounds": list(rounds.values()), "stats": stats, "tailers": tails,
            "coverage": {"calloutsComplete": True, "calloutPages": pages, "roundsComplete": True,
                         "calloutWalletsOutsideDeclaredProfile": len(callout_wallets_outside_profile),
                         "trackedCallouts": len(tracked), "nullTailerMetrics": sum(r.get("tailBuyers") is None for r in calls.values()),
                         "tailerArchivesCollected": len(tails),
                         "allTailerArchivesComplete": len(tails) == len(tracked) and all(t["complete"] for t in tails.values())},
            "ingestion": {"requests": client.requests, "cacheHits": client.hits, "transport": "browser-assisted" if client.transport else "http",
                          "provider": getattr(client, "provider", "pump-official"), "freshRead": client.requests > 0,
                          "httpEngine": getattr(client, "http_engine", "stdlib-http")},
            "receipts": client.receipts}
