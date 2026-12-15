"""Accounting invariants and regression cases, including a real routed receipt."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import unittest

from baglore.analysis import analyze, flow_adjusted_curve
from baglore.common import dec, stamp
from baglore.ledger import build_ledger
from baglore.normalize import normalize
from baglore.prices import Prices
from baglore.viewmodels import build_wrap

ROOT=Path(__file__).resolve().parents[1]
W="wallet-one";C="solana:CASH";A="solana:AAA";B="solana:BBB"
T=stamp("2026-01-01T00:00:00Z")


def dataset():
    return {"fixture_kind":"synthetic_accounting_case","subject":{"id":"owner"},"wallets":[{"network":"solana","address":W}],
            "period":{"from":"2026-01-01T00:00:00Z","to":"2026-02-01T00:00:00Z","timezone":"UTC"},
            "coverage":{"trades_complete":True,"transfers_complete":True,"native_flows_complete":False},
            "quote_assets":[C],"opening_complete":True,"opening":{},"trades":[],"transfers":[],"candles":{},"metadata":{}}


def leg(d,tx,at,source,target,qty_in,qty_out,price_in,price_out,identifier=None):
    row={"id":identifier or tx,"attributes":{"tx_hash":tx,"block_timestamp":at,"from_token_address":source,
         "to_token_address":target,"from_token_amount":str(qty_in),"to_token_amount":str(qty_out),
         "price_from_in_usd":str(price_in),"price_to_in_usd":str(price_out),"is_anomalous":False,
         "pool_address":"pool-A","pool_dex":"test-dex","kind":"buy","tx_from_address":W}}
    d["trades"].append({"network":"solana","wallet":W,"row":row})


def buy(d,tx,day,quantity,cost,token="AAA"):
    leg(d,tx,f"2026-01-{day:02d}T00:00:00Z","CASH",token,cost,quantity,1,Decimal(str(cost))/Decimal(str(quantity)))


def sell(d,tx,day,quantity,proceeds,token="AAA"):
    leg(d,tx,f"2026-01-{day:02d}T00:00:00Z",token,"CASH",quantity,proceeds,Decimal(str(proceeds))/Decimal(str(quantity)),1)


def transfer(d,tx,day,quantity,direction,source="external",target=W,wallet=W,token="AAA"):
    d["transfers"].append({"network":"solana","wallet":wallet,"row":{"id":tx+direction+wallet,
       "attributes":{"tx_hash":tx,"block_timestamp":f"2026-01-{day:02d}T00:00:00Z","direction":direction,
       "token_address":token,"amount_raw":str(quantity),"decimals":0,"from_address":source,"to_address":target}}})


def calculate(d):
    events,_=normalize(d)
    return build_ledger(d,events)


def card(report,number):
    return next(c for c in report["cards"] if c["number"]==number)


class AccountingTests(unittest.TestCase):
    def test_partial_sales_release_proportional_average_basis(self):
        d=dataset();buy(d,"b1",2,5,50);buy(d,"b2",3,5,100);sell(d,"s",4,4,80)
        l=calculate(d)
        self.assertEqual(l["positions"][A]["quantity"],Decimal(6))
        self.assertEqual(l["positions"][A]["cost_usd"],Decimal(90))
        self.assertEqual(l["realized_pnl_usd_gross_supported"],Decimal(20))

    def test_transfer_is_neither_income_nor_sale(self):
        d=dataset();buy(d,"b",2,10,100);transfer(d,"out",3,4,"out",W,"external")
        l=calculate(d)
        self.assertEqual(l["positions"][A]["cost_usd"],Decimal(60))
        self.assertEqual(l["realized_pnl_usd_gross_supported"],0)
        self.assertEqual(l["sales"],[])

    def test_internal_transfer_preserves_consolidated_inventory(self):
        d=dataset();d["wallets"].append({"network":"solana","address":"wallet-two"})
        d["opening"]={A:{"quantity":"10","cost_usd":"100","acquired_at":"2025-12-01T00:00:00Z"}}
        transfer(d,"move",2,4,"out",W,"wallet-two")
        transfer(d,"move",2,4,"in",W,"wallet-two",wallet="wallet-two")
        events,audit=normalize(d);l=build_ledger(d,events)
        self.assertEqual(audit["internal_transfers_excluded"],1)
        self.assertEqual(l["positions"][A]["quantity"],10)
        self.assertEqual(l["positions"][A]["cost_usd"],100)
        self.assertFalse(events)

    def test_unknown_deposit_basis_does_not_become_zero(self):
        d=dataset();transfer(d,"gift",2,10,"in");sell(d,"s",3,10,200)
        l=calculate(d)
        self.assertIsNone(l["sales"][0]["realized_usd_gross"])
        self.assertEqual(l["unknown_basis_disposals"],1)
        self.assertIsNone(l["realized_pnl_usd_gross_supported"])

    def test_unknown_opening_cannot_prove_full_exit(self):
        d=dataset();d["opening_complete"]=False;sell(d,"s",2,5,50)
        self.assertFalse(calculate(d)["sales"][0]["full_exit"])

    def test_known_zero_after_unknown_basis_allows_new_episode(self):
        d=dataset();transfer(d,"gift",2,5,"in");sell(d,"s1",3,5,50)
        buy(d,"b2",4,2,20);sell(d,"s2",5,2,40)
        l=calculate(d)
        self.assertIsNone(l["sales"][0]["realized_usd_gross"])
        self.assertEqual(l["sales"][1]["realized_usd_gross"],20)

    def test_opening_quantity_can_be_reconciled_from_closing(self):
        d=dataset();d["opening_complete"]=False
        d["closing"]={"complete":True,"at":d["period"]["to"],"balances":{}}
        buy(d,"b",2,5,50);sell(d,"s",3,5,75)
        l=calculate(d)
        self.assertEqual(l["realized_pnl_usd_gross_supported"],25)
        self.assertIn(A,l["opening_audit"]["derived_opening_assets"])

    def test_positive_opening_quantity_keeps_unknown_basis(self):
        d=dataset();d["opening_complete"]=False
        d["closing"]={"complete":True,"at":d["period"]["to"],"balances":{A:{"quantity":"2"}}}
        sell(d,"s",2,3,60)
        l=calculate(d)
        self.assertEqual(l["positions"][A]["quantity"],2)
        self.assertIsNone(l["sales"][0]["basis_usd"])

    def test_inconsistent_closing_does_not_invent_a_known_opening(self):
        d=dataset();d["opening_complete"]=False
        d["closing"]={"complete":True,"at":d["period"]["to"],"balances":{A:{"quantity":"1"}}}
        buy(d,"b",2,5,50)
        l=calculate(d)
        self.assertFalse(l["positions"][A]["exact"])
        self.assertEqual(l["opening_audit"]["opening_reconciliation_issues"][0]["kind"],"negative_implied_opening")

    def test_end_is_exclusive_and_warmup_basis_is_preserved(self):
        d=dataset();buy(d,"b",2,10,100);sell(d,"s",4,5,75);sell(d,"end",5,5,100)
        d["period"].update({"from":"2026-01-03T00:00:00Z","to":"2026-01-05T00:00:00Z"})
        l=calculate(d)
        self.assertEqual(l["realized_pnl_usd_gross_supported"],25)
        self.assertEqual(l["positions"][A]["quantity"],5)

    def test_asset_exchange_uses_one_consistent_transfer_value(self):
        d=dataset();buy(d,"b",2,5,30)
        leg(d,"exchange","2026-01-03T00:00:00Z","AAA","BBB",5,2,10,24)
        l=calculate(d)
        self.assertEqual(l["sales"][0]["realized_usd_gross"],18)
        self.assertEqual(l["positions"][B]["cost_usd"],48)

    def test_duplicate_pages_do_not_double_positions(self):
        d=dataset();buy(d,"b",2,10,100);d["trades"].append(deepcopy(d["trades"][0]))
        self.assertEqual(calculate(d)["positions"][A]["quantity"],10)

    def test_unknown_basis_excludes_period_contribution(self):
        d=dataset();transfer(d,"gift",2,3,"in");sell(d,"unknown",3,3,20)
        buy(d,"b",4,2,10,"BBB");sell(d,"s",5,2,30,"BBB")
        r=analyze(d)
        self.assertTrue(card(r,15)["eligible"])
        self.assertFalse(card(r,20)["eligible"])

    def test_contribution_does_not_divide_by_near_zero_net_pnl(self):
        d=dataset();buy(d,"ba",2,10,100);sell(d,"sa",3,10,300)
        buy(d,"bb",2,10,200,"BBB");sell(d,"sb",3,10,1,"BBB")
        c=card(analyze(d),20)
        self.assertTrue(c["eligible"])
        self.assertEqual(Decimal(c["values"]["share_of_positive_gains"]),1)
        self.assertEqual(Decimal(c["values"]["positive_realized_gains_usd"]),200)

    def test_nonfinite_amounts_rejected(self):
        for value in ["NaN","Infinity",True,None]:
            with self.assertRaises(ValueError):dec(value)


class StoryEvidenceTests(unittest.TestCase):
    def test_verified_exit_reentry_and_long_hold(self):
        d=dataset();buy(d,"b1",2,10,100);sell(d,"s1",5,10,150)
        buy(d,"b2",6,10,100);sell(d,"s2",16,10,150)
        r=analyze(d)
        self.assertTrue(card(r,3)["eligible"])
        self.assertEqual(card(r,3)["values"]["full_exit_cycles"],2)
        self.assertEqual(card(r,4)["values"]["holding_seconds_in_period"],10*86400)

    def test_early_entry_requires_a_real_dated_fact(self):
        d=dataset();buy(d,"b",2,10,100)
        at=T+86400
        d["candles"]={A:{"token":A,"pool":"pool-A","interval":3600,"bars":[[at+i*3600,10,30,10,20,100] for i in range(24)]}}
        self.assertFalse(card(analyze(d),6)["eligible"])
        d["token_facts"]={A:{"at":"2026-01-01T12:00:00Z","kind":"verified_creation","source":"fixture_creation_receipt"}}
        self.assertTrue(card(analyze(d),6)["eligible"])

    def test_exit_counterfactuals_require_full_window_and_full_exit(self):
        d=dataset();buy(d,"b",2,10,100);sell(d,"s",3,10,150)
        at=T+2*86400
        d["candles"]={A:{"token":A,"pool":"pool-A","interval":3600,"bars":[[at+i*3600,20,40,5,30,100] for i in range(24)]}}
        r=analyze(d)
        for n in [16,17,19]:self.assertTrue(card(r,n)["eligible"])
        d["candles"][A]["bars"].pop(3)
        for n in [16,17,19]:self.assertFalse(card(analyze(d),n)["eligible"])

    def test_unstitched_migration_does_not_create_a_fake_exit_story(self):
        d=dataset();buy(d,"b",2,10,100);sell(d,"s",3,10,150)
        at=T+2*86400
        d["candles"]={A:{"token":A,"pool":"pool-A","interval":3600,"bars":[[at+i*3600,20,40,5,30,100] for i in range(24)]}}
        d["token_facts"]={A:{"migration_at":"2026-01-03T12:00:00Z","migration_destination_pool":"new-pool"}}
        self.assertFalse(card(analyze(d),17)["eligible"])

    def test_small_position_and_character_are_grounded(self):
        d=dataset();buy(d,"b",2,10,100);sell(d,"s",3,10,250)
        self.assertTrue(card(analyze(d),22)["eligible"])
        for day in [4,5,6,7]:buy(d,"extra"+str(day),day,1,10)
        c=card(analyze(d),23)
        self.assertTrue(c["eligible"])
        self.assertGreaterEqual(len(c["values"]["facts"]),2)

    def test_activity_chapters_change_and_unusual_day(self):
        d=dataset()
        for day in range(2,12):buy(d,"early"+str(day),day,1,10)
        for i in range(8):buy(d,"spike"+str(i),10,1,10)
        for day in range(17,23):buy(d,"late"+str(day),day,1,10,"BBB")
        r=analyze(d)
        for n in [1,23,24,26,30]:self.assertTrue(card(r,n)["eligible"],str(n))

    def test_top_five_is_an_activity_list_not_profit(self):
        d=dataset()
        for i,token in enumerate(["AAA","BBB","CCC","DDD","EEE"]):buy(d,"b"+token,2+i,1,10,token)
        c=card(analyze(d),2)
        self.assertTrue(c["eligible"])
        self.assertEqual(len(c["values"]["tokens"]),5)
        self.assertIn("not profit rank",c["values"]["tokens"][0]["selection_reason"])

    def test_public_reports_without_permission_flags_enable_pair_twin_and_group(self):
        d=dataset();buy(d,"a",2,10,100);sell(d,"b",4,10,150)
        buy(d,"c",3,10,100,"BBB");sell(d,"e",5,10,150,"BBB")
        peers=[]
        for name in ["peer-one","peer-two"]:
            other=deepcopy(d);other["subject"]={"id":name}
            other["wallets"]=[{"network":"solana","address":name}]
            for row in other["trades"]:row["wallet"]=name;row["row"]["attributes"]["tx_from_address"]=name
            peers.append({"id":name,"report":analyze(other)})
        d["group"]={"id":"declared-group","member_ids":["owner","peer-one","peer-two"]}
        r=analyze(d,peers)
        for n in [11,12,13]:self.assertTrue(card(r,n)["eligible"],str(n))
        # Public comparisons still need the same observation period.
        for p in peers:p["report"]["period"]={**p["report"]["period"],"to":"2026-01-30T00:00:00Z"}
        for n in [11,12,13]:self.assertFalse(card(analyze(d,peers),n)["eligible"])

    def test_same_wallet_cannot_manufacture_a_participant_match(self):
        d=dataset();buy(d,"b",2,10,100);sell(d,"s",3,10,150)
        peer=deepcopy(d);peer["subject"]={"id":"alias"}
        r=analyze(d,[{"id":"alias","report":analyze(peer)}])
        self.assertFalse(card(r,11)["eligible"])

    def test_extreme_candle_and_zero_volume_do_not_make_hindsight_claims(self):
        p=Prices({A:{"token":A,"pool":"p","interval":3600,"bars":[[0,10,10000,1,10,1]]}})
        self.assertIsNone(p.window(A,0,3600,"p"))
        p=Prices({A:{"token":A,"pool":"p","interval":3600,"bars":[[0,10,10,10,10,0]]}})
        self.assertIsNone(p.window(A,0,3600,"p"))

    def test_candles_do_not_leak_future_or_pre_sale_extremes(self):
        p=Prices({A:{"token":A,"pool":"p","interval":3600,"bars":[[0,1,999,1,1,1],[3600,2,3,1,2,1],[7200,2,999,1,2,1]]}})
        self.assertEqual(p.at(A,3599,"p"),None)
        self.assertEqual(p.at(A,3600,"p"),1)
        w=p.window(A,1800,9000,"p")
        self.assertEqual(w["high"],3)
        self.assertEqual(w["from"],3600)
        self.assertEqual(w["to"],7200)

    def test_missing_candle_and_wrong_pool_are_not_silently_filled(self):
        p=Prices({A:{"token":A,"pool":"p","interval":3600,"bars":[[0,1,2,1,1,1],[7200,1,2,1,1,1]]}})
        self.assertIsNone(p.window(A,0,10800,"p"))
        self.assertIsNone(p.get(A,"other"))

    def test_round_trip_includes_realized_partial_profits(self):
        d=dataset();d["period"]["to"]="2026-01-01T03:00:00Z"
        leg(d,"buy","2026-01-01T00:00:00Z","CASH","AAA",100,10,1,10)
        leg(d,"partial","2026-01-01T01:00:00Z","AAA","CASH",5,150,30,1)
        d["candles"]={A:{"token":A,"pool":"pool-A","interval":3600,"bars":[[T,10,30,10,30,1],[T+3600,30,30,5,5,1],[T+7200,5,5,5,5,1]]}}
        c=card(analyze(d),18)
        self.assertTrue(c["eligible"])
        self.assertEqual(Decimal(c["values"]["peak_episode_pnl_usd_gross"]),200)
        self.assertEqual(Decimal(c["values"]["ending_episode_pnl_usd_gross"]),75)
        self.assertEqual(Decimal(c["values"]["given_back_usd"]),125)

    def test_deposit_does_not_manufacture_comeback(self):
        samples=[{"time":1,"equity_usd":100},{"time":2,"equity_usd":80},{"time":3,"equity_usd":200}]
        curve=flow_adjusted_curve(samples,[{"time":3,"usd":120}])
        self.assertEqual(curve[-1]["pnl_usd"],-20)
        d=dataset();d["coverage"].update(native_flows_complete=True,equity_complete=True)
        d["period"]["to"]="2026-01-01T00:00:02Z"
        d["equity_samples"]=[{"at":T+i,"equity_usd":v} for i,v in enumerate([100,80,200])]
        d["external_flows"]=[{"at":T+2,"usd":120}]
        def title_stats():
            return build_wrap(analyze(d),d,'fixture','Fixture')['stats']
        self.assertNotIn("recoveredDrawdown",title_stats())
        self.assertFalse(card(analyze(d),21)["eligible"])
        d["equity_samples"].append({"at":T+3,"equity_usd":240})
        d["period"]["to"]="2026-01-01T00:00:03Z"
        self.assertTrue(card(analyze(d),21)["eligible"])
        self.assertIs(title_stats()["recoveredDrawdown"],True)
        d["coverage"]["native_flows_complete"]=False
        self.assertFalse(card(analyze(d),21)["eligible"])
        self.assertNotIn("recoveredDrawdown",title_stats())

    def test_equity_marks_must_cover_the_requested_period(self):
        d=dataset();d["coverage"].update(native_flows_complete=True,equity_complete=True)
        d["equity_samples"]=[{"at":T,"equity_usd":100},{"at":T+1,"equity_usd":50},{"at":T+2,"equity_usd":200}]
        self.assertFalse(card(analyze(d),21)["eligible"])

    def test_missing_participants_do_not_create_twin_or_group(self):
        r=analyze(dataset())
        self.assertFalse(card(r,11)["eligible"])
        self.assertFalse(card(r,12)["eligible"])
        self.assertFalse(card(r,13)["eligible"])

    def test_incomplete_backfill_disables_pause_and_frequency_claims(self):
        d=dataset();buy(d,"a",2,1,10);buy(d,"b",20,1,10)
        self.assertTrue(card(analyze(d),29)["eligible"])
        d["coverage"]["trades_complete"]=False
        self.assertFalse(card(analyze(d),29)["eligible"])

    def test_unreviewed_category_is_not_a_narrative(self):
        d=dataset()
        for day in [2,3,4,5]:buy(d,"b"+str(day),day,1,10)
        d["metadata"]={A:{"categories":["Meme"]}}
        self.assertFalse(card(analyze(d),5)["eligible"])
        d["metadata"][A]["category_source"]="fixture-reviewed-category"
        self.assertTrue(card(analyze(d),5)["eligible"])

    def test_solana_addresses_keep_case(self):
        d=dataset();buy(d,"a",2,1,10,"AAA");buy(d,"b",3,1,10,"aaa")
        self.assertEqual(len(calculate(d)["positions"]),2)


class RealReceiptTests(unittest.TestCase):
    def test_real_wrapping_and_missing_route_hop_use_wallet_boundary(self):
        root=ROOT/"outputs/baglore-ledger-2026-12-05"
        source=json.loads((root/"lxdroper-dataset.json").read_text())
        for path in (root/"chain-receipts").glob('*.json'):
            receipt=json.loads(path.read_text());tx=receipt['signature']
            d={**source,"trades":[x for x in source['trades'] if x['row']['attributes']['tx_hash']==tx],
               "transfers":[x for x in source['transfers'] if x['row']['attributes']['tx_hash']==tx],"receipts":[receipt]}
            events,_=normalize(d)
            self.assertTrue(events[0]['receipt_verified'])
            self.assertTrue(events[0]['financial_trusted'])
            self.assertEqual(len(events[0]['deltas']),2)

    def test_four_real_route_legs_become_one_swap(self):
        root=ROOT/"outputs/baglore-api-validation-2026-12-05/coingecko"
        raw=json.loads((root/"sol-trades-old-page1.json").read_text())["body"]["data"]
        receipt=json.loads((root/"solana-receipt-crosscheck-v1.json").read_text())
        tx=receipt["signature"];wallet="6DQAGJT7VZPVBsuG4kn3AvpyHCEi7B2RFFvMZdbqQqqP"
        d=dataset();d["wallets"]=[{"network":"solana","address":wallet}]
        d["trades"]=[{"network":"solana","wallet":wallet,"row":r} for r in raw if r["attributes"]["tx_hash"]==tx]
        d["receipts"]=[receipt]
        e,audit=normalize(d)
        self.assertEqual(len(e),1)
        self.assertEqual(e[0]["route_legs"],4)
        self.assertEqual(len(e[0]["deltas"]),2)
        self.assertTrue(e[0]["receipt_verified"])
        self.assertEqual(e[0]["deltas"]["solana:GaBoXhERQ3vyV7d6zVPZafPuVcjnkVvhmPuFiVePAHWm"],Decimal("1020226.248037146"))
        self.assertNotIn("solana:CARDSccUMFKoPRZxt5vt3ksUbxEFEcnZ3H2pd3dKxYjp",e[0]["deltas"])


if __name__=="__main__":unittest.main()
