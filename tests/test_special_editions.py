import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from baglore.common import stamp
from baglore.fomo_wrap import build_fomo_wrap
from baglore.special_editions import SPECIAL_EDITIONS, match_special_edition, token_edition
from baglore.ui import PERSONAL, ROOT, SOCIAL, get_wrap, load, static_path


class SpecialEditionTests(unittest.TestCase):
    def test_registry_parity_and_exact_matching(self):
        js = (ROOT / "web/special-editions.js").read_text()
        self.assertEqual(json.loads(js.split("export const SPECIAL_EDITIONS = ", 1)[1].strip().removesuffix(";")),
                         SPECIAL_EDITIONS)
        self.assertEqual(len({entry["id"] for entry in SPECIAL_EDITIONS}), 16)
        for entry in SPECIAL_EDITIONS:
            chain, address = entry["chain"], entry["address"]
            with self.subTest(edition=entry["id"]):
                self.assertEqual(match_special_edition(chain, address), entry)
                self.assertEqual(match_special_edition(f"{chain}:{address}"), entry)
                self.assertEqual(match_special_edition(chain, address.swapcase()),
                                 None if chain == "solana" else entry)
        for alias, edition_id in (("sol", "ansem"), ("robinhood_chain", "meme"),
                                  ("binance", "binance-life"), ("bsc", "binance-life")):
            edition = next(entry for entry in SPECIAL_EDITIONS if entry["id"] == edition_id)
            self.assertEqual(match_special_edition(alias, edition["address"]), edition)

    def test_copycats_do_not_match(self):
        for ticker in ("$ANSEM", "$CATE", "$MEME", "$TRUMP"):
            edition = next(row for row in SPECIAL_EDITIONS if row["ticker"] == ticker)
            token = {"label": ticker, "network": edition["chain"], "contractAddress": "wrong"}
            self.assertIsNone(token_edition(token))
            self.assertIsNone(token_edition({**token, "network": "base", "contractAddress": edition["address"]}))
            self.assertIsNone(token_edition({"label": ticker}))

    def test_frank_snapshot_upgrades_heroes_and_uses_position_receipts(self):
        source = load(SOCIAL / "fomo/frankdegods.json")
        wrap = build_fomo_wrap(source, include_candidates=True)
        heroes = [c for c in wrap["cards"] if c.get("specialEdition") and c["kind"] != "special-edition"]
        self.assertTrue({"meme", "molt"} <= {c["specialEdition"]["id"] for c in heroes})
        self.assertFalse(any(c["kind"] == "special-edition" and c["id"] in wrap["defaultSelection"]
                             for c in wrap["cards"]))
        trades = {r["trade"]["id"]: r["trade"] for r in source["closedPositions"]}
        trades.update({r["trade"]["id"]: r["trade"] for r in source.get("activePositions", [])})
        trades.update({key: row["trade"] for key, row in source["details"].items()})
        for card in wrap["cards"]:
            if card["kind"] != "special-edition":
                continue
            facts = card["values"]
            self.assertEqual(facts.get("closedPositionCount", 0) + facts.get("openPositionCount", 0), len(card["receipts"]))
            for receipt in card["receipts"]:
                row = trades[receipt["url"].split("tradeId=")[-1]]
                self.assertEqual(receipt["at"], row["createdAt"] if receipt["label"] == "Open Fomo position" else row["closedAt"])
                self.assertEqual(match_special_edition(row["networkId"], row["tokenAddress"]), card["specialEdition"])
                self.assertLessEqual(stamp(wrap["period"]["from"]), stamp(receipt["at"]))
                self.assertLess(stamp(receipt["at"]), stamp(wrap["period"]["to"]))
            if "resultReceipt" in facts:
                reported = trades[facts["resultReceipt"]["url"].split("tradeId=")[-1]]
                self.assertEqual(facts["reportedPnl"], str(reported["realizedPnlUsd"]))
            self.assertNotIn("realizedPnl", facts)

    def test_aryan_snapshot_uses_wallet_swaps_and_separate_fomo_results(self):
        wrap = get_wrap("aryan", editorial=False)
        self.assertEqual({e["id"] for e in wrap["specialEditionsUnlocked"]}, {"trump", "pump", "stonk", "paid"})
        moments = [c for c in wrap["cards"] if c["kind"] == "special-edition"]
        self.assertEqual(sum(c["id"] in wrap["defaultSelection"] for c in moments), 1)
        indexed = {e["tx"]: e for e in load(PERSONAL / "pump-analysis.json")["events"] if e["type"] == "swap"}
        for card in moments:
            if card["values"]["sourceKind"] == "wallet":
                self.assertNotIn("reportedPnl", card["values"])
                self.assertNotIn("realizedPnl", card["values"])
                self.assertEqual(card["values"]["tradeCount"], len({r["transaction"] for r in card["receipts"]}))
                for receipt in card["receipts"]:
                    self.assertEqual(stamp(receipt["at"]), indexed[receipt["transaction"]]["time"])

    def test_local_art_is_served_inside_web_root(self):
        with TemporaryDirectory() as folder:
            web = Path(folder) / "web"
            art = web / "assets/art/tokens/ansem.png"
            art.parent.mkdir(parents=True)
            art.write_bytes(b"fixture")
            outside = Path(folder) / "outside.png"
            outside.touch()
            (art.parent / "escape.png").symlink_to(outside)
            with patch("baglore.ui.WEB", web):
                self.assertEqual(static_path("/assets/art/tokens/ansem.png"), art.resolve())
                self.assertIsNone(static_path("/assets/art/tokens/escape.png"))
