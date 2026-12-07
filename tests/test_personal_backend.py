from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest

from baglore.ui import ROOT,get_wrap
from baglore.viewmodels import build_wrap
from baglore.personal import attach_backend_profiles
from baglore.editorial import Editor,align_recap,assemble,fact_ids,candidate_state,fingerprint


class PersonalBackendTests(unittest.TestCase):
    def inputs(self):
        folder=ROOT/'outputs/baglore-aryan-2026-12-05'
        load=lambda name:json.loads((folder/name).read_text())
        wallet=build_wrap(load('pump-analysis.json'),load('pump-enriched.json'),'aryan','aryan')
        return wallet,load('profiles.json'),load('pump-backend-source.json'),load('fomo-backend-source.json')

    def test_current_sources_keep_the_two_profile_owners_and_the_wallet_separate(self):
        wallet,config,pump,fomo=self.inputs()
        model=attach_backend_profiles(wallet,config,pump,fomo)
        self.assertEqual(model['stats']['swaps'],93)
        self.assertEqual(model['stats']['fomoPositions'],32)
        self.assertEqual(model['profile']['wallet'],config['pump']['wallet'])
        self.assertEqual(model['profile']['id'],config['fomo']['id'])
        self.assertEqual(model['profileSources']['pump']['ingestion']['transport'],'http')
        self.assertEqual(model['profileSources']['fomo']['ingestion']['transport'],'http')
        call=next(c for c in model['cards'] if c['kind']=='best-call')
        self.assertEqual(call['token']['label'],'$X7')
        self.assertEqual(call['values']['peak'],11.84733755538828)
        thesis=next(c for c in model['cards'] if c['kind']=='fomo-thesis')
        self.assertEqual(thesis['values']['reportedPnl'],'425.385')
        self.assertEqual(thesis['storyPosition']['id'],'95eda238-5c69-488c-a1ac-15b7567bce47')
        self.assertEqual(thesis['values']['quote'],'earning $meta, just by holding $futradio. gud tek. time for people to wake up')
        self.assertEqual(thesis['values']['likes'],0)
        self.assertFalse(thesis['values']['showEngagement'])
        people=next(c for c in model['cards'] if c['kind']=='fomo-people')
        self.assertEqual([p['handle'] for p in people['values']['profiles']],['noy_cos','yashhsm','4manjz'])

    def test_foreign_profile_cannot_be_attached_to_the_personal_wallet(self):
        wallet,config,pump,fomo=self.inputs()
        for platform in ('pump','fomo'):
            p,f=deepcopy(pump),deepcopy(fomo)
            if platform=='pump':p['profile']['canonical_svm_wallet']='different-wallet'
            else:f['profile']['id']='different-owner'
            with self.assertRaises(ValueError):attach_backend_profiles(wallet,config,p,f)

    def test_personal_social_moments_survive_and_recap_contains_only_selected_source_values(self):
        m=attach_backend_profiles(*self.inputs())
        decisions=[{'id':c['id'],'value':3,'distinct':3,'fit':.98,'copy':'original'} for c in m['cards']]
        edited=assemble(m,decisions)
        selected=[c for c in edited['cards'] if c['id'] in edited['defaultSelection']]
        self.assertTrue({'moment-7','fomo-thesis','fomo-reciprocal'}.issubset(edited['defaultSelection']))
        seen=set()
        for c in selected:
            if c['id'] in ('cover','summary'):continue
            self.assertFalse(seen.intersection(fact_ids(c)))
            seen.update(fact_ids(c))
        summary=next(c for c in selected if c['id']=='summary')
        self.assertTrue(summary['personalRecap'])
        stories=summary['values']['stories']
        self.assertEqual([(s['label'],s['source']) for s in stories],[('Best public call','Pump · historical peak'),('Fomo thesis','Fomo · reported result')])
        self.assertEqual(str(stories[1]['value']),'425.385')
        self.assertNotIn('combinedPnl',summary['values'])
        script="import {recapSelection} from './web/recap.js';let data='';for await(const p of process.stdin)data+=p;const cards=JSON.parse(data);console.log(JSON.stringify(recapSelection(cards.filter(c=>c.id!=='fomo-thesis')).find(c=>c.id==='summary').values));"
        result=subprocess.run(['node','--input-type=module','-e',script],input=json.dumps(selected).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=ROOT,check=True)
        values=json.loads(result.stdout)
        self.assertFalse(any(s['cardId']=='fomo-thesis' for s in values['stories']))

    def test_profile_results_are_filtered_to_the_existing_wallet_period(self):
        model=attach_backend_profiles(*self.inputs())
        self.assertEqual(model['period']['to'],'2026-12-05T17:00:35Z')
        self.assertEqual(model['stats']['fomoPositions'],32)
        self.assertEqual(len(self.inputs()[3]['closedPositions']),33)

    def test_model_receives_real_pump_fomo_and_graph_wording(self):
        model=attach_backend_profiles(*self.inputs())
        rows={c['id']:c for c in candidate_state(model)['candidates']}
        self.assertIn('11.85×',rows['moment-7']['actualCardText']['text'])
        self.assertIn('+$425.39',rows['fomo-thesis']['actualCardText']['text'])
        self.assertIn('@noy_cos',rows['fomo-reciprocal']['actualCardText']['text'])
