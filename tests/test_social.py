from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from baglore.social import SocialClient, collect_fomo, collect_pump, validate_path, atomic_json
from baglore.ingest import FetchError
from baglore.jobs import IngestionJobs
from baglore.ui import get_wrap, ROOT

UID = "00000000-0000-0000-0000-000000000001"
A = "00000000-0000-0000-0000-000000000002"
B = "00000000-0000-0000-0000-000000000003"


def envelope(value):
    return {"success": True, "statusCode": 200, "responseObject": value}


class FakeSocial:
    requests = hits = 0
    transport = None
    receipts = []

    def __init__(self, values):
        self.values = iter(values)
        self.calls = []

    def get(self, path, params=None):
        self.calls.append((path, dict(params or {})))
        return next(self.values)


def trade(identity=A):
    return {"type": "spot", "trade": {"id": identity, "closedAt": "2026-06-01T00:00:00Z", "realizedPnlUsd": 50, "networkId": 1399811149}}


def fomo_page(rows, more, count=2):
    return envelope({"closedTrades": rows, "activeTrades": [], "closedCount": count, "hasNextPage": more})


def fomo_prefix():
    return [envelope({"id": UID, "userHandle": "test", "following": 3, "followers": 10}), envelope({"bestTrades": []})]


class SocialCollectionTests(unittest.TestCase):
    def test_short_fomo_page_is_not_terminal_and_cursor_uses_trade_uuid(self):
        c = FakeSocial(fomo_prefix() + [fomo_page([trade(A)], True), fomo_page([trade(B)], False), envelope([]), envelope(None)])
        data = collect_fomo(c, "test", detail_count=0, graph=False)
        self.assertEqual(c.calls[3][1]["lastTradeId"], A)
        self.assertTrue(data["coverage"]["closedSpotComplete"])
        self.assertEqual(len(data["closedPositions"]), 2)
        self.assertFalse(data["coverage"]["crossChainHistoryComplete"])

    def test_fomo_count_discrepancy_is_published_as_partial_not_complete(self):
        c = FakeSocial(fomo_prefix() + [fomo_page([trade(A)], False), envelope([]), envelope(None)])
        data = collect_fomo(c, "test", detail_count=0, graph=False)
        self.assertTrue(data["coverage"]["positionCursorExhausted"])
        self.assertFalse(data["coverage"]["closedSpotComplete"])
        self.assertEqual(data["coverage"]["closedCountDifference"], 1)

    def test_fomo_nonadvancing_cursor_and_budget_cap_cannot_claim_completion(self):
        for pages, cap in [([fomo_page([trade(A)], True), fomo_page([trade(A)], True)], 5),
                           ([fomo_page([trade(A)], True)], 1)]:
            with self.assertRaises(FetchError):
                collect_fomo(FakeSocial(fomo_prefix() + pages), "test", max_pages=cap, graph=False)

    def test_changed_count_and_wrong_detail_owner_are_rejected(self):
        pages = [fomo_page([trade(A)], True), fomo_page([trade(B)], False, count=3)]
        with self.assertRaises(FetchError):
            collect_fomo(FakeSocial(fomo_prefix() + pages), "test", graph=False)
        values = fomo_prefix() + [fomo_page([trade(A)], False, count=1), envelope([]), envelope(None),
                                 envelope({**trade(A), "userId": "different-owner"})]
        with self.assertRaises(FetchError):
            collect_fomo(FakeSocial(values), "test", graph=False, detail_count=1)

    def test_graph_unwraps_users_deduplicates_and_keeps_coverage_partial(self):
        values = fomo_prefix() + [fomo_page([], False, count=0), envelope([]), envelope(None),
                                 envelope({"users": [{"id": A}]}), envelope({"users": [{"id": B}]}),
                                 envelope({"users": []}), envelope({"users": [{"id": B}, {"id": B}]})]
        data = collect_fomo(FakeSocial(values), "test", detail_count=0)
        self.assertEqual(len(data["graph"]["following"]), 2)
        self.assertEqual(len(data["graph"]["followers"]), 1)
        self.assertFalse(data["coverage"]["graphComplete"])

    def test_social_cache_resumes_without_reusing_a_secret_or_making_a_network_call(self):
        with tempfile.TemporaryDirectory() as folder:
            first = SocialClient("fomo", folder, headers={"Cookie": "fixture-secret"}, transport=lambda _: envelope({"value": 1}))
            first.get("/v2/users/userHandle/test")
            second = SocialClient("fomo", folder, max_requests=0, transport=lambda _: self.fail("Unexpected network call"))
            self.assertEqual(second.get("/v2/users/userHandle/test")["responseObject"]["value"], 1)
            self.assertEqual(second.hits, 1)
            self.assertNotIn("fixture-secret", "".join(p.read_text() for p in Path(folder).glob("*.json")))
            # HTTP's all-chain header must never replay browser-default Solana cache pages.
            with self.assertRaises(FetchError):
                SocialClient("fomo", folder, max_requests=0).get("/v2/users/userHandle/test")

    def test_upstream_auth_error_is_never_cached_as_success(self):
        with tempfile.TemporaryDirectory() as folder:
            c = SocialClient("fomo", folder, transport=lambda _: {"success": False, "statusCode": 401})
            with self.assertRaises(FetchError):
                c.get("/v2/users/userHandle/test")
            self.assertFalse(list(Path(folder).glob("*.json")))

    def test_private_profile_is_not_collected_using_the_operator_session(self):
        c = FakeSocial([envelope({"id": UID, "userHandle": "test", "private": True})])
        with self.assertRaises(FetchError):
            collect_fomo(c, "test")
        self.assertEqual(len(c.calls), 1)

    def test_bridge_path_allowlist_rejects_mutations_auth_and_arbitrary_urls(self):
        for path in ["https://example.com/", "/v2/users/current/followingIds", "/v2/users/edit", "/auth/refresh", "/trades/../../auth"]:
            with self.assertRaises(FetchError):
                validate_path("fomo", path)

    def test_pump_wallet_identity_is_not_mistaken_for_the_profile_uuid(self):
        c = FakeSocial([{"userId": UID, "address": "wallet"},
                        {"callouts": [{"calloutId": A, "userId": "wallet", "author": {"userId": UID}, "tailBuyers": None}], "nextPageToken": ""},
                        {"rounds": [{"roundDate": "2026-01-01"}], "nextBefore": "opaque-date"},
                        {"rounds": [], "nextBefore": None}, {}])
        data = collect_pump(c, UID)
        self.assertEqual(c.calls[3][1]["before"], "opaque-date")
        self.assertTrue(data["coverage"]["calloutsComplete"])
        self.assertEqual(data["coverage"]["nullTailerMetrics"], 1)

    def test_pump_tailers_deduplicate_wallet_chain_pairs_across_pages(self):
        def tailer(i):
            return {"walletAddress": str(i), "chainId": 1399811149}
        c = FakeSocial([{"userId": UID, "address": "wallet"},
                        {"callouts": [{"calloutId": A, "userId": "wallet", "author": {"userId": UID}, "tailBuyers": 148}], "nextPageToken": ""},
                        {"rounds": [], "nextBefore": None}, {},
                        {"tailers": [tailer(i) for i in range(100)], "hasMore": True},
                        {"tailers": [tailer(i) for i in range(99, 148)], "hasMore": False}])
        data = collect_pump(c, UID, tailer_calls=1)
        self.assertEqual(c.calls[-1][1]["offset"], 100)
        self.assertEqual(len(data["tailers"][A]["rows"]), 148)

    def test_pump_author_mismatch_and_nonadvancing_archive_are_rejected(self):
        row = {"calloutId": A, "userId": "wallet", "author": {"userId": UID}}
        for pages in [[{"callouts": [{**row, "author": {"userId": B}}], "nextPageToken": ""}],
                      [{"callouts": [row], "nextPageToken": "same"}, {"callouts": [row], "nextPageToken": "same"}]]:
            with self.assertRaises(FetchError):
                collect_pump(FakeSocial([{"userId": UID, "address": "wallet"}] + pages), UID)

    def test_pump_accepts_the_profiles_explicit_canonical_evm_wallet(self):
        c = FakeSocial([{"userId": UID, "address": "sol-wallet", "canonical_evm_wallet": "0xAbC"},
                        {"callouts": [{"calloutId": A, "userId": "0xabc", "author": {"userId": UID}}], "nextPageToken": ""},
                        {"rounds": [], "nextBefore": None}, {}])
        self.assertEqual(len(collect_pump(c, UID)["callouts"]), 1)

    def test_other_chain_wallet_does_not_discard_a_callout_from_the_verified_author(self):
        c = FakeSocial([{"userId": UID, "address": "sol-wallet"},
                        {"callouts": [{"calloutId": A, "userId": "other-chain-wallet", "chain": "starknet:SN_MAIN", "author": {"userId": UID}}], "nextPageToken": ""},
                        {"rounds": [], "nextBefore": None}, {}])
        source = collect_pump(c, UID)
        self.assertEqual(len(source["callouts"]), 1)
        self.assertEqual(source["coverage"]["calloutWalletsOutsideDeclaredProfile"], 1)

    def test_exhausted_tailer_cursor_with_count_mismatch_is_still_partial(self):
        c = FakeSocial([{"userId": UID, "address": "wallet"},
                        {"callouts": [{"calloutId": A, "userId": "wallet", "author": {"userId": UID}, "tailBuyers": 2}], "nextPageToken": ""},
                        {"rounds": [], "nextBefore": None}, {},
                        {"tailers": [{"walletAddress": "one", "chainId": 56}], "hasMore": False}])
        data = collect_pump(c, UID)
        self.assertTrue(data["tailers"][A]["cursorExhausted"])
        self.assertFalse(data["tailers"][A]["complete"])
        self.assertFalse(data["coverage"]["allTailerArchivesComplete"])

    def test_failed_backend_job_preserves_the_last_successful_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "outputs/social/fomo/test.json"
            atomic_json(p, {"previous": "valid"})
            jobs = IngestionJobs(folder)
            jobs.jobs[A] = {"id": A, "status": "queued"}
            with patch("baglore.jobs.collect_fomo", side_effect=FetchError("Request budget reached")):
                jobs._run(A, {"platform": "fomo", "identity": "test", "transport": "http", "maxRequests": 1})
            self.assertEqual(jobs.get(A)["status"], "failed")
            self.assertEqual(json.loads(p.read_text()), {"previous": "valid"})
            jobs.worker.shutdown()


class FomoWrapTests(unittest.TestCase):
    def recorded_wrap(self):
        from baglore.fomo_wrap import build_fomo_wrap
        source = json.loads((ROOT / "outputs/baglore-frankdegods-2026-12-06/fomo-source.json").read_text())
        return build_fomo_wrap(source)

    def test_frank_uses_real_api_data_without_inventing_ledger_or_annual_profit(self):
        wrap = self.recorded_wrap()
        self.assertEqual(wrap["stats"], {"positions": 1071, "tokens": 767})
        self.assertEqual(len(wrap["defaultSelection"]), 12)
        self.assertFalse(wrap["coverage"]["historyComplete"])
        top = next(c for c in wrap["cards"] if c["kind"] == "fomo-position")
        self.assertEqual(top["token"]["asset"], "bnb:0xbeea1d618e533a387d941f58a7d4c9b7bd377777")
        self.assertEqual(top["values"]["reportedPnl"], "758687.65")
        self.assertNotIn("realized_pnl_usd_gross", top["values"])
        self.assertNotIn("swaps", wrap["stats"])
        self.assertNotIn("$ORE", [p["token"]["label"] for p in next(c for c in wrap["cards"] if c["kind"] == "fomo-top-five")["positions"]])

    def test_social_card_uses_two_observed_edges_not_viewer_relative_flags(self):
        card = next(c for c in self.recorded_wrap()["cards"] if c["kind"] == "fomo-people")
        self.assertEqual([p["handle"] for p in card["values"]["profiles"]], ["kv4rl"])
        self.assertEqual(card["values"]["observedCount"], 1)
        self.assertIn("partial", card["sourceNote"])

    def test_direct_six_chain_snapshot_includes_the_actual_cross_chain_standouts(self):
        from baglore.fomo_wrap import build_fomo_wrap
        source = json.loads((ROOT / "outputs/baglore-frankdegods-2026-12-06/fomo-direct-source.json").read_text())
        wrap = build_fomo_wrap(source)
        self.assertEqual(source["ingestion"]["transport"], "http")
        self.assertEqual(source["ingestion"]["cacheHits"], 0)
        self.assertEqual(source["coverage"]["historyNetworkIds"], [1, 56, 143, 4663, 8453, 1399811149])
        self.assertEqual(wrap["stats"], {"positions": 2168, "tokens": 1479})
        self.assertFalse(wrap["coverage"]["historyComplete"])
        rows = next(c for c in wrap["cards"] if c["kind"] == "fomo-top-five")["positions"]
        meme = next(p for p in rows if p["token"]["label"] == "$MEME")
        self.assertEqual(meme["token"]["network"], "Robinhood")
        self.assertEqual(meme["reportedPnl"], "411089.48")

    def test_wrong_supplemental_trade_owner_cannot_enter_the_wrap(self):
        from baglore.fomo_wrap import build_fomo_wrap
        source = json.loads((ROOT / "outputs/social/fomo/frankdegods.json").read_text())
        first = next(iter(source["details"].values()))
        first["userId"] = "different-user"
        with self.assertRaises(ValueError):
            build_fomo_wrap(source)

    def test_real_losses_are_ranked_separately_and_reach_the_default_deck_and_recap(self):
        from baglore.fomo_wrap import build_fomo_wrap
        source = json.loads((ROOT / "outputs/baglore-frankdegods-2026-12-06/fomo-direct-source.json").read_text())
        wrap = build_fomo_wrap(source)
        cards = {c["id"]: c for c in wrap["cards"]}
        losses = cards["fomo-losses"]["positions"]
        self.assertEqual([p["token"]["label"] for p in losses], ["$4Stock", "$e/acc", "$CLAWSTR", "$AI", "$KLED"])
        self.assertEqual([p["reportedPnl"] for p in losses], ["-120819.21", "-67456.54", "-67194.12", "-66811.99", "-60889.01"])
        self.assertEqual(cards["fomo-toughest"]["values"]["reportedPnl"], "-120819.21")
        self.assertEqual(cards["fomo-toughest"]["token"]["network"], "BNB")
        self.assertEqual(cards["summary"]["values"]["toughest"]["id"], "3548e927-a0bd-49ee-89e3-9675f05fa57b")
        self.assertIn("fomo-losses", wrap["defaultSelection"])
        self.assertIn("fomo-toughest", wrap["defaultSelection"])
        self.assertEqual(len(wrap["defaultSelection"]), 10)

    def test_one_sided_history_does_not_invent_a_win_or_loss(self):
        from baglore.fomo_wrap import build_fomo_wrap
        source = json.loads((ROOT / "outputs/baglore-frankdegods-2026-12-06/fomo-direct-source.json").read_text())
        for identity, expected, absent in [("3548e927-a0bd-49ee-89e3-9675f05fa57b", "fomo-toughest", "fomo-breakthrough"),
                                           ("7deb5a25-7e7a-45e2-abef-8f427a86846e", "fomo-breakthrough", "fomo-toughest")]:
            with self.subTest(position=identity):
                fixture = deepcopy(source)
                fixture["closedPositions"] = [r for r in source["closedPositions"] if r["trade"]["id"] == identity]
                fixture["details"] = {}
                cards = {c["id"]: c for c in build_fomo_wrap(fixture)["cards"]}
                self.assertIn(expected, cards)
                self.assertNotIn(absent, cards)


if __name__ == "__main__":
    unittest.main()
