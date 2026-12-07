import unittest
from copy import deepcopy

from baglore.ui import get_wrap, static_path, load, PERSONAL
from baglore.personal import attach_profiles
from baglore.viewmodels import build_wrap, token_trade_days, trading_weeks
from baglore.common import stamp


class CardPayloadTests(unittest.TestCase):
    def test_only_eligible_moments_are_offered_and_duplicate_default_beat_is_omitted(self):
        wrap=get_wrap('lxdroper')
        ids={c['id'] for c in wrap['cards']}
        self.assertNotIn('moment-21',ids)
        self.assertIn('moment-22',ids)
        self.assertNotIn('moment-22',wrap['defaultSelection'])
        self.assertEqual(len(wrap['defaultSelection']),13)
        self.assertEqual(wrap['stats']['swaps'],307)

    def test_unknown_basis_does_not_become_a_fake_profit_card(self):
        wrap=get_wrap('cupsey')
        self.assertEqual(wrap['stats']['supportedDisposals'],0)
        self.assertNotIn('moment-15',{c['id'] for c in wrap['cards']})

    def test_price_chart_has_no_future_candles_and_keeps_actual_exit_price(self):
        card=next(c for c in get_wrap('lxdroper')['cards'] if c['number']==17)
        graph=card['chart']
        self.assertEqual(graph['points'][0]['value'],float(card['values']['exit_price_usd']))
        self.assertTrue(all(p['time']<=graph['to'] for p in graph['points']))
        self.assertEqual(len(graph['points']),graph['candles']+1)

    def test_static_routes_cannot_serve_credentials_or_escape_web_root(self):
        for path in ['/.env.local','/../.env.local','/%2e%2e/.env.local','/.git/config','/../../etc/passwd']:
            self.assertIsNone(static_path(path))
        self.assertIsNotNone(static_path('/index.html'))

    def personal_inputs(self):
        return (build_wrap(load(PERSONAL/'pump-analysis.json'),load(PERSONAL/'pump-enriched.json'),'aryan','aryan'),
                deepcopy(load(PERSONAL/'profiles.json')))

    def test_personal_story_keeps_fomo_reported_profit_out_of_wallet_metrics(self):
        wrap=attach_profiles(*self.personal_inputs())
        self.assertEqual(wrap['stats']['swaps'],93)
        self.assertEqual(len(wrap['defaultSelection']),15)
        card=next(c for c in wrap['cards'] if c['id']=='fomo-thesis')
        self.assertEqual(card['values']['reportedPnl'],425.385)
        self.assertEqual(card['platform'],'Fomo')
        self.assertNotIn('realized_pnl_usd_gross',card['values'])

    def test_reciprocal_follows_use_stable_ids_and_keep_partial_graph_visible(self):
        card=next(c for c in attach_profiles(*self.personal_inputs())['cards'] if c['kind']=='reciprocal')
        self.assertEqual({p['handle'] for p in card['values']['profiles']},{'noy_cos','yashhsm','4manjz'})
        self.assertFalse(card['values']['complete'])
        self.assertEqual(card['values']['followersReturned'],16)
        self.assertEqual(card['values']['reportedFollowers'],39)

    def test_incomplete_archive_or_wrong_account_cannot_create_personal_claims(self):
        base,source=self.personal_inputs()
        source['pump']['archive']['nextPageToken']='more'
        source['fomo']['thesis']['userId']='another-user'
        model=attach_profiles(base,source)
        ids={c['id'] for c in model['cards']}
        self.assertNotIn('moment-7',ids)
        self.assertNotIn('fomo-thesis',ids)
        self.assertNotIn('publicCalls',model['stats'])
        self.assertNotIn('bestCall',next(c for c in model['cards'] if c['kind']=='summary')['highlights'])

    def test_wrong_winner_or_wrong_wallet_is_rejected(self):
        base,source=self.personal_inputs()
        source['pump']['bestCall']['peak']=99
        self.assertNotIn('moment-7',{c['id'] for c in attach_profiles(base,source)['cards']})
        source['pump']['wallet']='unrelated-wallet'
        with self.assertRaises(ValueError):attach_profiles(base,source)

    def test_star_rhythm_matches_the_seven_real_trades(self):
        card=next(c for c in get_wrap('aryan')['cards'] if c['kind']=='soulmate')
        rhythm=card['tradeDays']
        self.assertEqual((rhythm['buys'],rhythm['sells'],rhythm['transactions'],rhythm['activeDays']),(4,3,7,5))
        self.assertEqual([d['date'] for d in rhythm['days']],['2026-09-08','2026-09-09','2026-09-11','2026-09-12','2026-09-13'])
        self.assertEqual([len(d['sides']) for d in rhythm['days']],[1,1,1,2,2])

    def test_trade_days_use_local_midnight_and_exclude_duplicates_and_transfers(self):
        asset='solana:example'
        def event(tx,at,quantity,kind='swap'):
            return {'id':tx,'network':'solana','tx':tx,'time':stamp(at),'type':kind,'deltas':{asset:quantity}}
        a=event('a','2026-09-07T18:29:59Z','1e-40')
        report={'period':{'from':'2026-09-07T00:00:00Z','to':'2026-09-09T00:00:00Z','timezone':'Asia/Kolkata'},
                'events':[a,a,event('b','2026-09-07T18:30:00Z','-5'),event('c','2026-09-07T19:00:00Z','20','transfer'),
                          event('d','2026-09-09T00:00:00Z','30'),event('e','2026-09-08T12:00:00Z','0')]}
        rhythm=token_trade_days(report,asset)
        self.assertEqual((rhythm['buys'],rhythm['sells']),(1,1))
        self.assertEqual([d['date'] for d in rhythm['days']],['2026-09-07','2026-09-08'])

    def test_weekly_activity_keeps_quiet_weeks_and_conserves_trade_count(self):
        report={'period':{'from':'2026-09-01T00:00:00Z','to':'2026-10-01T00:00:00Z','timezone':'UTC'},
                'events':[{'id':str(i),'tx':str(i),'network':'solana','time':stamp(at),'type':'swap'}
                          for i,at in enumerate(['2026-09-07T12:00:00Z','2026-09-28T12:00:00Z'])]}
        self.assertEqual([w['trades'] for w in trading_weeks(report)],[1,0,0,1])
        wrap=get_wrap('aryan')
        self.assertEqual(sum(w['trades'] for w in wrap['activityWeeks']),wrap['stats']['swaps'])

    def test_opening_trade_does_not_turn_a_sale_into_a_buy(self):
        card=next(c for c in get_wrap('aryan')['cards'] if c['kind']=='opening-trade')
        self.assertEqual(card['openingTrade']['side'],'sell')
        self.assertIsNone(card['openingTrade']['priceUsd'])


if __name__=='__main__':unittest.main()
