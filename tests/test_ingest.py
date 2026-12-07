import tempfile
import unittest

from baglore.common import iso
from baglore.ingest import CoinGecko, FetchError, fetch_history, fetch_closing


class FakeClient:
    def __init__(self,responses):self.responses=iter(responses);self.calls=[]
    def get(self,path,params):self.calls.append((path,dict(params)));return next(self.responses)


def page(rows=None,cursor=None):return {"data":rows or [],"meta":{"next_cursor":cursor}}
def row(at,identifier="x"):return {"id":identifier,"attributes":{"block_timestamp":iso(at)}}


class IngestionTests(unittest.TestCase):
    def test_cursor_is_opaque_and_windows_never_exceed_thirty_days(self):
        c=FakeClient([page([row(1)],"opaque+/="),page([row(2)]),page([row(30*86400+1)])])
        records,windows=fetch_history(c,"solana","w","trades",0,31*86400)
        self.assertEqual(c.calls[1][1]["cursor"],"opaque+/=")
        self.assertEqual(len(records),3)
        self.assertTrue(all(int(q['to'])-int(q['from'])<=30*86400 for _,q in c.calls))
        self.assertEqual(len(windows),2)

    def test_short_nonterminal_page_keeps_paging(self):
        c=FakeClient([page([row(1)],"next"),page([row(2)])])
        rows,_=fetch_history(c,"solana","w","trades",0,100)
        self.assertEqual(len(rows),2)
        self.assertEqual(len(c.calls),2)

    def test_page_cap_and_repeated_cursor_fail_closed(self):
        with self.assertRaises(FetchError):fetch_history(FakeClient([page([row(1)],"x")]),"solana","w","trades",0,100,max_pages=1)
        with self.assertRaises(FetchError):fetch_history(FakeClient([page([row(1)],"x"),page([row(2)],"x")]),"solana","w","trades",0,100)

    def test_missing_terminal_contract_is_not_assumed_complete(self):
        with self.assertRaises(FetchError):fetch_history(FakeClient([{"data":[]}]),"solana","w","trades",0,100)

    def test_exclusive_end_is_not_counted_twice(self):
        c=FakeClient([page([row(0),row(100)])])
        rows,_=fetch_history(c,"solana","w","trades",0,100)
        self.assertEqual(len(rows),1)

    def test_out_of_window_record_is_rejected(self):
        with self.assertRaises(FetchError):fetch_history(FakeClient([page([row(101)])]),"solana","w","trades",0,100)

    def test_request_budget_does_not_make_an_unbudgeted_call(self):
        with tempfile.TemporaryDirectory() as cache:
            c=CoinGecko("fixture-key",cache,max_requests=0)
            with self.assertRaises(FetchError):c.get("/ping")
            self.assertEqual(c.requests,0)

    def test_balance_page_change_is_not_a_consistent_closing_snapshot(self):
        def balance(time,address,total=2):
            return {"data":{"attributes":{"total_holdings":total,"networks":[{"network":"solana","last_updated_at":time}],
                     "balances":[{"network":"solana","address":address,"balance_raw":"1","decimals":0}]}}}
        c=FakeClient([balance("2026-01-01T00:00:00Z","a"),balance("2026-01-01T00:00:01Z","b")])
        with self.assertRaises(FetchError):fetch_closing(c,"solana","w")


if __name__=="__main__":unittest.main()
