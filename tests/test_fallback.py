from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import patch

from baglore.editorial import (Editor, EditorialError, MODEL, SUPPORT_THRESHOLD,
                               editorial_cards, is_publishable)
from baglore.fallback import build
from baglore.library import FlowError, UserLibrary
from baglore.jobs import IngestionJobs
from baglore.recovery import recover_wrap
from baglore.social import atomic_json


def position(identity, pnl):
    address = 'So11111111111111111111111111111111111111112' if identity == 'gain' else '11111111111111111111111111111111'
    return {'id':identity, 'token':{'asset':'solana:'+address,'label':'$'+identity.upper()},
            'reportedPnl':str(pnl), 'basis':'100', 'returnRatio':str(pnl/100),
            'openedAt':'2026-01-02T00:00:00Z', 'closedAt':'2026-02-01T00:00:00Z',
            'entryPrice':1, 'exitPrice':1+pnl/100,
            'url':'https://fomo.family/profile/reader?tradeId='+identity}


def model():
    def card(identity,kind,values):
        return {'id':identity,'kind':kind,'title':identity,'description':identity,'values':values,
                'receipts':[{'url':'https://fomo.family/profile/reader','label':'Fomo'}]}
    return {'id':'reader','sourceType':'fomo','profile':{'name':'Reader','handle':'@reader'},
            'period':{'from':'2026-01-01T00:00:00Z','to':'2026-03-01T00:00:00Z','timezone':'UTC','label':'2026'},
            'stats':{'positions':2,'tokens':2},'coverage':{'financialNote':'Reported by Fomo.'},
            'cards':[card('cover','cover',{}),
                     card('audience','fomo-audience',{'followers':3,'following':5,'rank':None,'observedAt':'2026-02-01T00:00:00Z'}),
                     card('gain','fomo-position',position('gain',40)),
                     card('loss','fomo-position',position('loss',-25)),
                     card('seasons','fomo-seasons',{'months':[{'month':'2026-01','positions':1},{'month':'2026-02','positions':1}],
                                                  'positions':2,'busiest':{'month':'2026-01','positions':1}}),
                     card('summary','summary',{})],
            'defaultSelection':['cover','audience','gain','loss','seasons','summary']}


def text_snapshot(m):
    return {c['id']:{'headline':[c['title'].upper()],'text':[c['title']]} for c in m['cards']}


class Client:
    def __init__(self,support=.1,fit=.99,quality=3):
        self.requests=0;self.support=support;self.fit=fit;self.quality=quality
    def evaluate(self,m):
        self.requests+=1;answers={}
        for i,c in enumerate(editorial_cards(m)):
            answers.update({f'c{i}_copy':{'choice':'original','confidence':1},
                            f'c{i}_original_fit':{'noul':.99},f'c{i}_fit':{'noul':self.fit},
                            f'c{i}_value':{'score':self.quality},f'c{i}_distinct':{'score':self.quality}})
        return {'answers':answers,'usage':{'input_tokens':100,'output_tokens':10}}
    def review_decks(self,options):
        self.requests+=1;answers={'preferred':{'choice':'social_first','confidence':1}}
        for key in options:
            answers[key+'_supported']={'noul':self.support}
            answers[key+'_quality']={'score':3,'confidence':1}
        usage={'input_tokens':100,'output_tokens':7}
        return {'answers':answers,'usage':usage,'rawResponse':{'model':MODEL,'answers':answers,'usage':usage}}


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.renderer=patch('baglore.editorial.rendered_text',side_effect=text_snapshot);self.renderer.start()
    def tearDown(self):self.renderer.stop()

    def test_rejected_decks_use_supported_cards_even_when_quality_scores_are_zero(self):
        source=model();before=deepcopy(source)
        with tempfile.TemporaryDirectory() as root:
            editor=Editor(root);result=editor.curate(source,client=Client(quality=0))
            self.assertEqual(SUPPORT_THRESHOLD,.8)
            self.assertEqual(result['editorial']['status'],'supported-fallback')
            self.assertTrue(is_publishable(result))
            self.assertTrue({'gain','loss','audience'}<=set(result['defaultSelection']))
            self.assertEqual(result['cards'][-1]['values']['selectedStoryIds'],result['defaultSelection'][1:-1])
            audit=json.loads(editor.path(source).with_suffix('.deck-review.json').read_text())
            self.assertEqual(audit['response']['rawResponse']['model'],MODEL)
            self.assertEqual(audit['response']['answers']['compact_supported']['noul'],.1)
        self.assertEqual(source,before)

    def test_fallback_cache_and_completed_snapshot_reload_without_model_calls(self):
        with tempfile.TemporaryDirectory() as root:
            editor=Editor(root);source=model();first=editor.curate(source,client=Client())
            again=Client();second=editor.curate(source,client=again)
            self.assertEqual(again.requests,0)
            self.assertEqual(first['defaultSelection'],second['defaultSelection'])
            self.assertEqual(editor.completed('reader')['editorial']['status'],'supported-fallback')
            library=UserLibrary(root);saved=library.save('user_Reader',second)
            self.assertEqual(library.get('user_Reader',saved['id'])['defaultSelection'],first['defaultSelection'])
            with self.assertRaises(KeyError):library.get('user_Other',saved['id'])

    def test_arithmetic_errors_and_duplicate_position_facts_are_excluded(self):
        source=model();bad=deepcopy(source['cards'][2]);bad['id']='bad';bad['values']['basis']='0'
        duplicate=deepcopy(source['cards'][2]);duplicate['id']='gain-copy'
        unsupported={'id':'cultural','kind':'special-edition','values':{},'title':'bonus','description':'bonus'}
        source['cards'].extend([bad,duplicate,unsupported])
        decisions=[{'id':c['id'],'fit':.99} for c in source['cards']]
        result,_=build(source,decisions,.8)
        self.assertNotIn('bad',result['defaultSelection']);self.assertNotIn('cultural',result['defaultSelection'])
        self.assertEqual(sum(c['kind']=='fomo-position' and c['values']['id']=='gain' for c in result['cards']),1)

    def test_low_support_is_never_overridden_by_quality_or_a_social_badge(self):
        source=model();source['cards'][1]['values']['rank']=1
        with tempfile.TemporaryDirectory() as root:
            editor=Editor(root)
            with self.assertRaises(EditorialError) as caught:editor.curate(source,client=Client(fit=.79,quality=4))
            self.assertEqual(caught.exception.code,'insufficient-supported-cards')
            self.assertFalse(editor.completed_path('reader').exists())
            self.assertTrue(editor.path(source).with_suffix('.deck-review.json').exists())

    def test_provider_errors_do_not_activate_the_rejection_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            editor=Editor(root);client=Client()
            client.review_decks=lambda _: (_ for _ in ()).throw(EditorialError('authentication-required','fixture'))
            with self.assertRaises(EditorialError):editor.curate(model(),client=client)
            self.assertFalse(editor.completed_path('reader').exists())

    def test_tampered_fallback_metadata_or_facts_cannot_enter_the_library(self):
        with tempfile.TemporaryDirectory() as root:
            ready=Editor(root).curate(model(),client=Client())
            for change in ['support','value','headline']:
                altered=deepcopy(ready)
                if change=='support':altered['editorial']['fallbackChecks'][0]['support']=.79
                elif change=='value':next(c for c in altered['cards'] if c['id']=='gain')['values']['reportedPnl']='1000000'
                else:altered['cards'][1]['editorialHeadline']=['INVENTED INTENT']
                self.assertFalse(is_publishable(altered))
                with self.assertRaises(FlowError):UserLibrary(root).save('user_Reader',altered)

    def test_rejected_refresh_preserves_an_already_approved_plan(self):
        with tempfile.TemporaryDirectory() as root:
            source=model();editor=Editor(root);approved=editor.curate(source,client=Client(support=.98))
            before=editor.path(source).read_bytes()
            result=editor.curate(source,refresh=True,client=Client())
            self.assertEqual(result['editorial']['status'],'curated')
            self.assertTrue(result['editorial']['retainedAfterRejectedReview'])
            self.assertEqual(result['defaultSelection'],approved['defaultSelection'])
            self.assertEqual(editor.path(source).read_bytes(),before)

    def prepare_job(self,root):
        source=model();source['id']='wrap-'+'a'*32
        source['generation']={'snapshotAt':'2026-03-01T00:00:01Z','inputs':{'wallet':None,'pump':None,'fomo':'profile-id'},'resolution':None}
        job={'id':str(uuid.uuid4()),'platform':'combined','owner':'user_Reader','status':'failed',
             'inputs':{'fomo':'https://fomo.family/profile/reader?source=share_link','timezone':'UTC'},
             'createdAt':'2026-03-01T00:00:00Z','startedAt':'2026-03-01T00:00:00Z',
             'completedAt':'2026-03-01T00:00:02Z','error':'editing unavailable'}
        atomic_json(Path(root)/'.cache/wraps'/(source['id']+'.json'),source)
        atomic_json(Path(root)/'.cache/ingestion-jobs'/(job['id']+'.json'),job)
        Editor(root).curate(source,client=Client())
        return source,job

    def test_recovery_saves_for_original_owner_and_live_job_reads_adopt_it(self):
        with tempfile.TemporaryDirectory() as root:
            source,job=self.prepare_job(root);manager=IngestionJobs(root,lambda _:None)
            try:
                dry=recover_wrap(root,job['id'],source['id'])
                self.assertEqual(dry['status'],'ready-to-save');self.assertEqual(UserLibrary(root).list('user_Reader'),[])
                result=recover_wrap(root,job['id'],source['id'],apply=True)
                self.assertEqual(result['status'],'complete')
                self.assertEqual(manager.get_for('user_Reader',job['id'])['wrapId'],result['wrapId'])
                self.assertEqual(manager.list_for('user_Reader')[0]['status'],'complete')
                self.assertTrue(recover_wrap(root,job['id'],source['id'],apply=True)['alreadyComplete'])
                self.assertEqual(len(UserLibrary(root).list('user_Reader')),1)
                with self.assertRaises(KeyError):manager.get_for('user_Other',job['id'])
                with self.assertRaises(KeyError):UserLibrary(root).get('user_Other',result['wrapId'])
            finally:manager.worker.shutdown(wait=True)

    def test_recovery_rejects_a_different_profile_or_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            source,job=self.prepare_job(root);path=Path(root)/'.cache/ingestion-jobs'/(job['id']+'.json')
            wrong=deepcopy(job);wrong['inputs']['fomo']='someone_else';atomic_json(path,wrong)
            with self.assertRaisesRegex(ValueError,'different Fomo'):recover_wrap(root,job['id'],source['id'],True)
            atomic_json(path,job);source['generation']['snapshotAt']='2026-03-02T00:00:00Z'
            atomic_json(Path(root)/'.cache/wraps'/(source['id']+'.json'),source)
            with self.assertRaisesRegex(ValueError,'not generated by this job'):recover_wrap(root,job['id'],source['id'],True)
            self.assertEqual(UserLibrary(root).list('user_Reader'),[])

    def test_live_recovery_refresh_rejects_foreign_or_active_job_updates(self):
        with tempfile.TemporaryDirectory() as root:
            source,job=self.prepare_job(root);manager=IngestionJobs(root,lambda _:None)
            try:
                recover_wrap(root,job['id'],source['id'],True)
                path=Path(root)/'.cache/ingestion-jobs'/(job['id']+'.json');saved=json.loads(path.read_text())
                foreign=deepcopy(saved);foreign['owner']='user_Other';atomic_json(path,foreign)
                self.assertEqual(manager.get_for('user_Reader',job['id'])['status'],'failed')
                manager.jobs[job['id']]['status']='running';atomic_json(path,saved)
                self.assertEqual(manager.get_for('user_Reader',job['id'])['status'],'running')
            finally:manager.worker.shutdown(wait=True)

    def test_no_supported_fallback_moments_get_an_insufficient_history_status(self):
        with tempfile.TemporaryDirectory() as root:
            manager=IngestionJobs(root,lambda _: (_ for _ in ()).throw(AssertionError('No edition should be saved')))
            identity=str(uuid.uuid4());manager._add({'id':identity,'owner':'user_Reader','platform':'combined','status':'queued','createdAt':'2026-01-01'})
            try:
                receipt={'editorial':{'status':'insufficient-supported-cards','message':'No supported moments.'}}
                with patch('baglore.pipeline.generate_wrap',return_value=receipt):manager._run_combined(identity,{})
                self.assertEqual(manager.get_for('user_Reader',identity)['status'],'insufficient-data')
            finally:manager.worker.shutdown(wait=True)


if __name__=='__main__':unittest.main()
