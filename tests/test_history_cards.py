import unittest

from baglore.common import iso
from baglore.editorial import fact_ids, candidate_state
from baglore.fallback import supported
from baglore.history_cards import DAY, KINDS, PAGES, historical_cards, pool_window
from baglore.ingest import FetchError

T = 1773000000
A, B, C, POOL = (x*43 for x in 'ABCD')
MODEL = {'profile':{'handle':'@reader'}, 'period':{'from':iso(T-DAY), 'to':iso(T+40*DAY),
         'timezone':'UTC','label':'2026'},'sourceType':'fomo','stats':{}}


def opening(mint, identity, active=False):
    return {'userId':'one','trade':{
        'id':identity, 'tokenAddress':mint, 'networkId':1399811149,
        'tokenMetadata':{'symbol':'COIN'},'createdAt':iso(T),
        'closedAt':None if active else iso(T+DAY),
        'sumSwapOpen':3, 'sumSwapClosed':0 if active else 3, 'humanTokenAmount':3 if active else 0,
        'sumTransferIn':0, 'sumTransferOut':0}}


def source():
    return {'profile':{'id':'one','userHandle':'reader'},'snapshotAt':iso(T+40*DAY),
            'closedPositions':[opening(A,'first'),opening(C,'other'),opening(C,'again')],
            'activePositions':[opening(B,'held',True)]}


def trade(i, at, owner=None, mint=C):
    return {'id':str(i), 'attributes':{'tx_from_address':owner or 'wallet'+str(i),
            'from_token_address':mint,'to_token_address':B,'block_timestamp':iso(at)}}


class Data:
    def get(self, path, query):
        if path.endswith('/trades/range'):
            count = 60 if query['to'] < T else 20
            return {'data':[trade(i, query['from']) for i in range(count)],
                    'meta':{'next_cursor':None}}
        def token(m):
            info = {'address':m}
            if m != C:
                info['launchpad_details']={'completed':True, 'completed_at':iso(T+(120 if m==A else -60)),
                                           'migrated_destination_pool_address':POOL}
            return {'attributes':info,'relationships':{'top_pools':{'data':[{'id':'p'}]}}}
        return {'data':list(map(token,(A,B,C))),'included':[{'type':'pool','id':'p',
                'relationships':{'base_token':{'data':{'id':'solana_'+C}}},
                'attributes':{'address':POOL,'pool_created_at':iso(T-500)}}]}


class HistoricalTests(unittest.TestCase):
    def cards(self, data=None):
        cards,_=historical_cards(MODEL,Data(),fomo=data or source())
        return {c['kind']:c for c in cards}

    def test_all_five_are_supported_rendered_candidates_with_duplicate_protection(self):
        cards=self.cards()
        self.assertEqual(set(cards),set(KINDS))
        for card in cards.values():
            self.assertTrue(supported(card,MODEL))
        actual=candidate_state({**MODEL,'cards':list(cards.values())})
        self.assertEqual(len(actual['candidates']),5)
        for row in actual['candidates']:
            self.assertGreater(len(row['actualCardText']['text']),8)
            self.assertTrue(row['copyOptions']['original'])
        self.assertEqual(cards['collection']['values']['repeat'],1)
        self.assertEqual(cards['collection']['values']['distinct'],3)  # Same symbol, three mints.
        self.assertTrue(fact_ids(cards['packed-house']) & fact_ids(cards['where-did-they-go']))
        self.assertIn('first',fact_ids(cards['before-graduation']))

    def test_rejects_changed_evidence(self):
        cards=self.cards()
        for key, change in [('collection',{'repeat':40}),('before-graduation',{'offsetSeconds':1}),
                            ('early-still-here',{'daysOpen':39}),('packed-house',{'asset':'wrong'})]:
            cards[key]['values'].update(change)
            self.assertFalse(supported(cards[key],MODEL))
        cards['where-did-they-go']['values']['after']['from']=iso(T)
        self.assertFalse(supported(cards['where-did-they-go'],MODEL))

    def test_no_time_travel_transfer_only_or_unrelated_accounts(self):
        for change in [{'sumSwapClosed':1},{'humanTokenAmount':0},{'sumTransferIn':4},
                       {'isExternallyReceived':True},{'createdAt':iso(T-50)}]:
            src=source();src['activePositions'][0]['trade'].update(change)
            self.assertNotIn('early-still-here',self.cards(src))
        src=source();src['snapshotAt']=iso(T+50*DAY)
        self.assertNotIn('early-still-here',self.cards(src))
        src=source();src['closedPositions'][0]['userId']='other'
        self.assertNotIn('before-graduation',self.cards(src))
        src=source();src['activePositions'][0]['trade']['sumSwapOpen']=0
        self.assertNotIn('collection',self.cards(src))

    def test_incomplete_markets_only_drop_the_dependent_cards(self):
        class Broken(Data):
            def get(self,path,query):
                if '/trades/' in path:raise FetchError('budget')
                return super().get(path,query)
        cards,diag=historical_cards(MODEL,Broken(),fomo=source())
        self.assertEqual({c['kind'] for c in cards},set(KINDS)-{'packed-house','where-did-they-go'})
        self.assertIn('incomplete-window',diag['errors'])
        cards,_=historical_cards(MODEL,None,fomo=source())
        self.assertEqual([c['kind'] for c in cards],['collection'])

    def test_paginated_counts_deduplicate_both_sides_and_require_a_terminal_cursor(self):
        class Pages:
            def __init__(self,*pages):self.pages=iter(pages)
            def get(self,path,q):
                assert q['from']==T-60 and q['to']==T-1
                rows,cursor=next(self.pages)
                return {'data':rows,'meta':{'next_cursor':cursor}}
        first=[trade(1,T-60),trade(2,T-10)]
        client=Pages((first,'next'),([first[1],trade(3,T-1,'wallet1')],None))
        window=pool_window(client,C,POOL,T,60)
        self.assertEqual((window['wallets'],window['trades']),(2,3))
        for client in (Pages((first,'x'),(first,'x')),Pages(*[(first,str(i)) for i in range(PAGES)]),
                       Pages(([trade(4,T)],None)),Pages(([trade(4,T-5,mint=A)],None))):
            with self.assertRaises(ValueError):
                pool_window(client,C,POOL,T,60)

    def test_wallet_holds_require_an_exact_open_episode_and_matching_closing_balance(self):
        event={'type':'swap','time':T,'network':'solana','tx':'sample','deltas':{'solana:'+B:4}}
        ep={'asset':'solana:'+B,'opened_at':T,'closed_at':None,'opening_inherited':False,
            'balance_exact':True,'buys':[{'time':T}]}
        report={'period':MODEL['period'],'metrics':{'token_activity':{'solana:'+B:1}},
                'events':[event], 'ledger':{'episodes':[ep]}}
        data={'coverage':{'trades_complete':True},'metadata':{'solana:'+B:{'symbol':'TEST'}},
              'closing':{'complete':True,'at':MODEL['period']['to'],'balances':{'solana:'+B:{'quantity':'4'}}}}
        def result():
            return historical_cards(MODEL,Data(),dataset=data,report=report)[0]
        self.assertEqual(result()[0]['kind'],'early-still-here')
        ep['balance_exact']=False
        self.assertFalse(result())
        ep['balance_exact']=True
        data['closing']['balances'].clear()
        self.assertFalse(result())
