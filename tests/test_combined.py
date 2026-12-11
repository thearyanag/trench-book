from copy import deepcopy
from datetime import datetime,timezone
import json
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch,Mock

from baglore.analysis import analyze
from baglore.combined import build_combined_wrap,bounded_candidates,InsufficientData
from baglore.common import json_safe
from baglore.editorial import candidate_state,questions_for,MAX_BYTES,MODEL
from baglore.fomo_wrap import build_fomo_wrap
from baglore.identity import profile_reference,solana_address,parse_pump_profile
from baglore.ingest import FetchError
from baglore.jobs import IngestionJobs
from baglore.pipeline import generation_options,generate_wrap
from baglore.viewmodels import build_wrap

ROOT=Path(__file__).resolve().parents[1]
PERSONAL=ROOT/'outputs/baglore-aryan-2026-12-05'


def inputs():
    read=lambda name:json.loads((PERSONAL/name).read_text())
    data=read('pump-enriched.json')
    return build_wrap(read('pump-analysis.json'),data,'pending','Wallet'),read('pump-backend-source.json'),read('fomo-backend-source.json'),data


class CombinedInputTests(unittest.TestCase):
    def test_strict_wallet_and_profile_references(self):
        wallet,pump,_,_=inputs();address=wallet['profile']['wallet']
        self.assertTrue(solana_address(address));self.assertTrue(solana_address('1'*32))
        for invalid in ('0x'+'1'*40,'1'*31,'O'*44,'file:///etc/passwd',None):self.assertFalse(solana_address(invalid))
        self.assertEqual(profile_reference('https://pump.fun/profile/thearyanag','pump'),'thearyanag')
        self.assertEqual(profile_reference('https://fomo.family/profile/_0xaryan?tradeId=x','fomo'),'_0xaryan')
        self.assertEqual(profile_reference('@_0xaryan','fomo'),'_0xaryan')
        for url in ('http://pump.fun/profile/name','https://evil.example/profile/name','https://pump.fun@evil.example/profile/name',
                    'https://pump.fun/profile/a/b','https://pump.fun/profile/%2f..%2f','file:///profile/name'):
            with self.subTest(url=url),self.assertRaises(ValueError):profile_reference(url,'pump')

    def test_pump_page_resolution_uses_json_identity_and_rejects_ambiguity(self):
        profile={'userId':'a6666666-1234-1234-1234-123456789abc','username':'different_trader','canonical_svm_wallet':'1'*32}
        def html(p):return '<script>self.__next_f.push('+json.dumps([1,'row:'+json.dumps({'serverUser':p})])+')</script>'
        result=parse_pump_profile(html(profile),'different_trader','https://pump.fun/profile/different_trader')
        self.assertEqual(result['userId'],profile['userId'])
        self.assertEqual(parse_pump_profile(html(profile),'1'*32,'url')['userId'],profile['userId'])
        with self.assertRaises(FetchError):parse_pump_profile(html(profile),'not_the_user','url')
        other={**profile,'userId':'b6666666-1234-1234-1234-123456789abc'}
        with self.assertRaises(FetchError):parse_pump_profile(html(profile)+html(other),'different_trader','url')
        with self.assertRaises(FetchError):parse_pump_profile('<script>doAnything()</script>','different_trader','url')

    def test_generation_bounds_and_calendar_timezone(self):
        valid=generation_options({'pump':'https://pump.fun/profile/thearyanag','fomo':'_0xaryan',
                                  'from':'2026-01-01T00:00:00+05:30','to':'2026-12-06T00:00:00Z'})
        self.assertEqual(valid['from'],'2025-12-31T18:30:00Z')
        for change in ({'wallet':'0x'+'1'*40},{'pump':'https://evil.example/name'},{'to':None},
                       {'budgets':{'pump':999999}},{'maxPages':0},{'refresh':'false'},{'timezone':'invalid/zone'},
                       {'from':'2020-01-01','to':'2026-01-01'},{'untrustedUrl':'https://evil.example'}):
            with self.subTest(change=change),self.assertRaises(ValueError):generation_options({**valid,**change})
        with self.assertRaises(ValueError):generation_options({})


class CombinedAssemblyTests(unittest.TestCase):
    def test_other_profile_names_and_uuids_work_without_any_identity_registry(self):
        wallet,pump,fomo,data=inputs()
        replacements={pump['profileId']:'11111111-1234-1234-1234-123456789abc',
                      fomo['profile']['id']:'22222222-1234-1234-1234-123456789abc'}
        def replace(node):
            if isinstance(node,dict):return {k:replace(v) for k,v in node.items()}
            if isinstance(node,list):return [replace(v) for v in node]
            return replacements.get(node,node) if isinstance(node,str) else node
        pump,fomo=replace(pump),replace(fomo);pump['profile']['username']='another_pump';fomo['profile']['userHandle']='another_fomo'
        m=build_combined_wrap(wallet,pump,fomo,slug='wrap-another',metadata=data['metadata'])
        self.assertEqual(m['profile']['handle'],'@another_fomo')
        self.assertEqual(m['profileSources']['pump']['profileId'],pump['profileId'])
        self.assertEqual(next(c for c in m['cards'] if c['kind']=='best-call')['subjectHandle'],'@another_pump')
        self.assertEqual(next(c for c in m['cards'] if c['kind']=='fomo-thesis')['values']['profiles'][0]['id'],fomo['profile']['id'])

    def test_generic_replay_needs_no_personal_config_and_keeps_source_values_separate(self):
        wallet,pump,fomo,data=inputs()
        m=build_combined_wrap(wallet,pump,fomo,slug='wrap-test',metadata=data['metadata'])
        self.assertEqual(m['stats']['swaps'],93);self.assertEqual(m['stats']['fomoPositions'],32)
        self.assertEqual(m['walletLabel'],'Pump wallet')
        call=next(c for c in m['cards'] if c['kind']=='best-call')
        self.assertEqual(call['values']['peak'],11.84733755538828)
        self.assertEqual(call['subjectHandle'],'@thearyanag')
        thesis=next(c for c in m['cards'] if c['kind']=='fomo-thesis')
        self.assertIn('earning $meta',thesis['values']['quote']);self.assertFalse(thesis['values']['showEngagement'])
        summary=next(c for c in m['cards'] if c['id']=='summary')
        self.assertNotIn('combinedPnl',summary['values']);self.assertTrue(summary['personalRecap'])

    def test_a_different_supplied_wallet_is_not_merged_or_attributed_to_pump(self):
        _,pump,fomo,_=inputs()
        folder=ROOT/'outputs/baglore-ledger-2026-12-05'
        report=json.loads((folder/'lxdroper-analysis.json').read_text());data=json.loads((folder/'lxdroper-enriched.json').read_text())
        wallet=build_wrap(report,data,'pending','Wallet');m=build_combined_wrap(wallet,pump,fomo,slug='wrap-other',metadata=data['metadata'])
        self.assertEqual(m['walletLabel'],'Wallet');self.assertEqual(m['stats']['swaps'],report['metrics']['swap_transactions'])
        self.assertIn('ledgers were not merged',m['coverage']['note'])
        for c in m['cards']:
            if c['id'].startswith('moment-') and c['kind']!='best-call':self.assertEqual(c['subjectHandle'],wallet['profile']['walletShort'])
        self.assertNotIn('combinedPnl',next(c for c in m['cards'] if c['id']=='summary')['values'])

    def test_foreign_profile_content_is_rejected(self):
        wallet,pump,fomo,data=inputs()
        pump['callouts'][0]['author']['userId']='another-owner'
        with self.assertRaises(ValueError):build_combined_wrap(wallet,pump,fomo,metadata=data['metadata'])
        wallet,pump,fomo,data=inputs();fomo['closedPositions'][0]['userId']='another-owner'
        with self.assertRaises(ValueError):build_combined_wrap(wallet,pump,fomo,metadata=data['metadata'])

    def test_optional_sources_and_empty_fomo_do_not_invent_positions(self):
        wallet,pump,fomo,data=inputs()
        self.assertEqual(build_combined_wrap(wallet,slug='wallet-only')['sourceType'],'wallet')
        self.assertTrue(any(c['kind']=='best-call' for c in build_combined_wrap(wallet,pump,metadata=data['metadata'])['cards']))
        for key in ('closedPositions','topTheses','topFumbles'):fomo[key]=[]
        fomo['details']={};fomo['coverage'].update(reportedClosedSpotCount=0,closedCountDifference=0)
        m=build_combined_wrap(wallet,None,fomo,metadata=data['metadata'])
        self.assertEqual(m['stats']['fomoPositions'],0)
        self.assertFalse(any(c['kind'] in ('fomo-position','fomo-thesis') for c in m['cards']))
        native=build_combined_wrap(None,None,fomo,period=wallet['period'])
        self.assertTrue(any(c['kind']=='fomo-people' for c in native['cards']))
        fomo['graph']['following']=[];fomo['graph']['followers']=[]
        with self.assertRaises(InsufficientData):build_combined_wrap(None,None,fomo,period=wallet['period'])

    def test_empty_wallet_does_not_publish_a_fabricated_trading_story(self):
        _,_,_,data=inputs();data['trades']=[];data['transfers']=[];data['closing']={};data['opening']={}
        data['opening_complete']=False;data['metadata']={};data['candles']={}
        report=json_safe(analyze(data));wallet=build_wrap(report,data,'empty','Empty wallet')
        self.assertEqual(wallet['stats']['swaps'],0)
        with self.assertRaises(InsufficientData):build_combined_wrap(wallet)

    def test_missing_peak_evidence_and_partial_archives_use_supported_copy(self):
        wallet,pump,_,data=inputs();pump['coverage']['calloutsComplete']=False
        m=build_combined_wrap(wallet,pump,metadata=data['metadata']);c=next(c for c in m['cards'] if c['kind']=='best-call')
        self.assertEqual(c['title'],'A call worth remembering');self.assertEqual(c['recapLabel'],'Public call')
        self.assertNotIn('publicCalls',m['stats'])
        for row in pump['callouts']:row['maxMultiplierAt']=None
        self.assertFalse(any(c['kind']=='best-call' for c in build_combined_wrap(wallet,pump)['cards']))

    def test_year_boundary_and_cross_year_periods_are_not_truncated(self):
        wallet,_,fomo,_=inputs();period={**wallet['period'],'from':'2025-12-31T18:30:00Z'}
        native=build_fomo_wrap(fomo,year=2026,period=period,allow_empty=True)
        self.assertEqual(native['stats']['positions'],32);self.assertEqual(native['period']['label'],'Jan 1 – Dec 5, 2026')
        period={**period,'from':'2025-12-15T00:00:00Z'}
        native=build_fomo_wrap(fomo,year=2025,period=period,allow_empty=True)
        self.assertEqual(native['stats']['positions'],32)
        seasons=next(c for c in native['cards'] if c['kind']=='fomo-seasons')
        self.assertIn('2026-09',{m['month'] for m in seasons['values']['months']})

    def test_calendar_caption_uses_the_report_timezone(self):
        wallet,_,_,_=inputs();wallet['period']['to']='2026-12-06T22:31:23Z'
        script="import {describeCard} from './web/cards.js';let s='';for await(const p of process.stdin)s+=p;const m=JSON.parse(s);console.log(describeCard(m.cards.find(c=>c.kind==='conviction'),m,{handle:true,amounts:true}));"
        result=subprocess.run(['node','--input-type=module','-e',script],input=json.dumps(wallet),text=True,capture_output=True,cwd=ROOT,check=True)
        self.assertIn('Dec 7',result.stdout)

    def test_editorial_input_fits_budget_without_losing_core_social_moments(self):
        wallet,pump,fomo,data=inputs();m=bounded_candidates(build_combined_wrap(wallet,pump,fomo,metadata=data['metadata']))
        payload={'model':MODEL,'state':candidate_state(m),'questions':questions_for(m)}
        self.assertLess(len(json.dumps(payload,ensure_ascii=False).encode()),MAX_BYTES)
        self.assertTrue({'cover','summary','moment-7','fomo-thesis','fomo-reciprocal','fomo-toughest'}<={c['id'] for c in m['cards']})


class CombinedJobTests(unittest.TestCase):
    def test_combined_job_preserves_job_id_and_exposes_wrap_id_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            jobs=IngestionJobs(tmp)
            try:
                with patch('baglore.pipeline.generate_wrap',return_value={'wrapId':'wrap-generated','wrapUrl':'/?wrap=wrap-generated'}):
                    job=jobs.submit({'platform':'combined','fomo':'some_user'})
                    jobs.worker.shutdown(wait=True)
                result=jobs.get(job['id']);self.assertEqual(result['id'],job['id'])
                self.assertEqual(result['wrapId'],'wrap-generated');self.assertEqual(result['status'],'complete')
            finally:jobs.worker.shutdown(wait=True)

    def test_one_pipeline_orchestrates_collection_calculation_and_atomic_publication(self):
        wallet,pump,fomo,data=inputs();client=Mock(requests=0,hits=0);client.get.return_value={'data':[]}
        opts={'pump':'thearyanag','fomo':'_0xaryan','from':wallet['period']['from'],'to':wallet['period']['to'],'editorial':False,'refresh':False}
        with tempfile.TemporaryDirectory() as tmp,patch('baglore.pipeline.credentials',return_value={}),\
             patch('baglore.pipeline.SocialClient',return_value=client),patch('baglore.pipeline.CoinGecko',return_value=client),\
             patch('baglore.pipeline.coingecko_key',return_value='not-a-real-key'),\
             patch('baglore.pipeline.public_pump_profile',return_value={'userId':pump['profileId'],'username':'thearyanag'}),\
             patch('baglore.pipeline.collect_pump',return_value=pump),patch('baglore.pipeline.collect_fomo',return_value=fomo),\
             patch('baglore.pipeline.fetch_dataset',return_value=data) as fetch,patch('baglore.pipeline.enrich',side_effect=lambda c,d,**kw:d),\
             patch('baglore.artwork.cache_fomo_artwork',return_value={}),patch('baglore.artwork.cache_wallet_artwork',return_value={}):
            receipt=generate_wrap(tmp,opts)
            self.assertEqual(fetch.call_args.args[1],pump['profile']['canonical_svm_wallet'])
            path=Path(tmp)/'.cache/wraps'/(receipt['wrapId']+'.json');self.assertTrue(path.is_file())
            published=json.loads(path.read_text());self.assertEqual(published['period']['label'],'Jan 1 – Dec 5, 2026')
            self.assertEqual(published['generation']['inputs']['pump'],pump['profileId'])
            with patch('baglore.ui.ROOT',Path(tmp)):
                from baglore.ui import get_wrap,wrap_ids
                self.assertIn(receipt['wrapId'],wrap_ids());self.assertEqual(get_wrap(receipt['wrapId'])['stats']['swaps'],93)
            fresh=[generate_wrap(tmp,{**opts,'refresh':True})['wrapId'] for _ in range(2)]
            self.assertEqual(len(set(fresh)),2)
            self.assertNotIn(receipt['wrapId'],fresh)
            self.assertTrue(all((Path(tmp)/'.cache/wraps'/(identity+'.json')).is_file() for identity in fresh))


if __name__=='__main__':unittest.main()
