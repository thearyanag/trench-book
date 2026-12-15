from copy import deepcopy
import io
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock

from baglore.editorial import assemble
from baglore.ui import Handler, get_wrap
from baglore.library import FlowError
from baglore.video import VIDEO_CAPACITY, VIDEO_WORKERS, VideoExports, snapshot_id, validate_options, verify_video

ROOT=Path(__file__).resolve().parents[1]


def model():
    return {'id':'test','period':{'timezone':'UTC'},'profile':{'handle':'@test'},
            'cards':[{'id':'cover'},{'id':'one','value':42},{'id':'two'},{'id':'summary'}],
            'defaultSelection':['cover','one','two','summary']}


def options(m):
    return {'wrap':m['id'],'snapshotId':snapshot_id(m),'cards':m['defaultSelection'],
            'amounts':True,'handle':True,'music':True,'motion':True,'timezone':'UTC'}


class Request(Handler):
    def __init__(self,path,body=None,headers=None):
        self.path=path;encoded=json.dumps(body).encode() if body is not None else b''
        self.headers={'Host':'127.0.0.1:8766','Origin':'http://127.0.0.1:8766',
                      'Content-Type':'application/json','Content-Length':str(len(encoded)),**(headers or {})}
        self.server=SimpleNamespace(server_port=8766,local_preview=True)
        self.rfile=io.BytesIO(encoded);self.wfile=io.BytesIO();self.response_headers={}
    def send_response(self,code):self.code=code
    def send_header(self,key,value):self.response_headers[key]=value
    def end_headers(self):pass


class VideoRuntimeTests(unittest.TestCase):
    def test_background_export_reuses_manual_signature_and_never_takes_the_last_slot(self):
        m={**model(),'id':'book-'+'a'*32}
        with tempfile.TemporaryDirectory() as tmp:
            manager=VideoExports(tmp,lambda _:m)
            manager.worker.shutdown();manager.worker=Mock()
            with patch.object(manager,'_revision',return_value='current'):
                def submit(owner='user_one',background=True,**changes):
                    return manager.submit({**options(m),**changes},owner=owner,background=background)
                with self.assertRaises(ValueError):submit(background='true')
                with self.assertRaises(ValueError):submit(owner=None)
                first=submit()
                self.assertEqual(first['id'],submit(background=False)['id'])
                self.assertNotIn('background',first['options'])
                with self.assertRaises(FlowError):submit(motion=False)
                for owner in ('user_two','user_three','user_four'):
                    self.assertTrue(submit(owner=owner)['background'])
                self.assertEqual(manager.worker.submit.call_count,VIDEO_WORKERS)
                with self.assertRaisesRegex(FlowError,'recap'):submit(owner='user_five')
                changed=submit(background=False,music=False)
                self.assertNotEqual(first['id'],changed['id'])
                self.assertEqual(manager.worker.submit.call_count,VIDEO_WORKERS+1)
                for job in manager.jobs.values():
                    job['status']='complete'
                self.assertEqual(submit()['id'],first['id'])
                with self.assertRaises(FlowError):submit(motion=False)
                manager.jobs.update({str(n):{**manager.jobs[first['id']],'wrapId':'other',
                                             'owner':'user_five','signature':'other'} for n in range(4)})
                with self.assertRaises(FlowError):submit(owner='user_five')
                self.assertEqual(submit(owner='user_five',background=False)['status'],'queued')

    def test_full_queue_still_reuses_the_correct_owners_video(self):
        m={**model(),'id':'book-'+'b'*32}
        with tempfile.TemporaryDirectory() as tmp:
            manager=VideoExports(tmp,lambda _:m)
            self.assertEqual(VIDEO_WORKERS,4)
            self.assertEqual(VIDEO_CAPACITY,20)
            manager.worker.shutdown();manager.worker=Mock()
            with patch.object(manager,'_revision',return_value='current'):
                rows=[manager.submit(options(m),owner=f'user_{i}') for i in range(VIDEO_CAPACITY)]
                self.assertEqual(len({job['id'] for job in rows}),VIDEO_CAPACITY)
                with self.assertRaisesRegex(FlowError,'queue is full'):
                    manager.submit(options(m),owner='user_extra')
                self.assertEqual(manager.submit(options(m),owner='user_0')['id'],rows[0]['id'])
                self.assertEqual(manager.worker.submit.call_count,VIDEO_CAPACITY)

    def test_track_check_detects_short_video_even_if_audio_fills_the_container(self):
        video=dict(codec_type='video',codec_name='h264',width=1080,height=1920,start_time='0',duration='64.566667')
        audio=dict(codec_type='audio',codec_name='aac',start_time='0',duration='69.4')
        with patch('baglore.video.subprocess.run') as probe:
            probe.return_value.stdout=json.dumps({'streams':[video,audio]})
            with self.assertRaises(ValueError):verify_video('film',{'duration':69.4},True)
            video['duration']='69.4'
            probe.return_value.stdout=json.dumps({'streams':[video,audio]})
            verify_video('film',{'duration':69.4},True)
            probe.return_value.stdout=json.dumps({'streams':[video]})
            verify_video('film',{'duration':69.4},False)
            with self.assertRaises(ValueError):verify_video('film',{'duration':69.4},True)

    def test_native_failure_reuses_the_same_job_and_removes_partial_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            m=model()
            manager=VideoExports(tmp,lambda _:m)
            calls=[]
            def render(identity,folder,url,script,settings):
                calls.append(script)
                self.assertFalse((folder/'film.partial.mp4').exists())
                (folder/'picture.mp4').write_bytes(b'picture')
                (folder/'film.partial.mp4').write_bytes(script.encode())
                if len(calls)==1:raise ValueError('invalid timestamps')
                (folder/'poster.jpg').write_bytes(b'poster')
                return {'duration':10}
            with patch.object(manager,'_revision',return_value='current'),patch.object(manager,'_render',side_effect=render),patch('baglore.video.ThreadingHTTPServer'):
                job=manager.submit(options(m))
                manager.worker.shutdown(wait=True)
                result=manager.get(job['id'])
                self.assertEqual(result['status'],'complete')
                self.assertEqual(result['engine'],'chrome')
                self.assertEqual(calls,['scripts/video/render.mjs','scripts/render_wrap_video.mjs'])
                self.assertEqual(len(manager.jobs),1)

class VideoExportTests(unittest.TestCase):
    def test_snapshot_changes_with_visible_facts_but_not_editorial_request_metadata(self):
        m=model();before=snapshot_id(m)
        m['editorial']={'requests':2,'cacheHit':False};self.assertEqual(snapshot_id(m),before)
        m['snapshotId']='ignored';self.assertEqual(snapshot_id(m),before)
        m['generation']={'snapshotAt':'a-new-audit-time','ingestion':{'requests':0}};self.assertEqual(snapshot_id(m),before)
        m['cards'][1]['value']=43;self.assertNotEqual(snapshot_id(m),before)

    def test_canonical_selection_cannot_rewrite_reorder_or_invent_card_data(self):
        m=model();o=options(m);o['cards']=['summary','two','cover']
        selected=validate_options(o,m)
        self.assertEqual([c['id'] for c in selected['cards']],['cover','two','summary'])
        self.assertEqual(len(m['cards']),4)
        for change in ({'cards':['cover','one','one','summary']},{'cards':['cover','fake','summary']},
                       {'cards':['one','summary']},{'cards':['cover']},{'values':{'profit':999999}},
                       {'snapshotId':'stale'},{'wrap':'another-profile'}):
            with self.subTest(change=change),self.assertRaises(ValueError):validate_options({**options(m),**change},m)

    def test_export_privacy_flags_and_timezone_are_typed(self):
        m=model()
        for flag in ('amounts','handle','music','motion'):
            with self.subTest(flag=flag),self.assertRaises(ValueError):validate_options({**options(m),flag:'false'},m)
        for zone in ('invalid/place',[],'../.env.local'):
            with self.subTest(zone=zone),self.assertRaises(ValueError):validate_options({**options(m),'timezone':zone},m)
        valid={**options(m),'amounts':False,'handle':False,'music':False,'motion':False}
        self.assertEqual(len(validate_options(valid,m)['cards']),4)

    def test_jobs_deduplicate_and_bound_the_render_queue(self):
        m=model()
        with tempfile.TemporaryDirectory() as tmp:
            manager=VideoExports(tmp,lambda _:deepcopy(m))
            try:
                with patch.object(manager,'_revision',return_value='test-revision'),patch.object(manager,'_run'):
                    first=manager.submit(options(m));same=manager.submit({**options(m),'amounts':False})
                    self.assertEqual(first['id'],same['id']);self.assertNotIn('signature',first)
                    self.assertTrue(first['currentRenderer'])
                    self.assertNotIn('renderer',first)
                    self.assertFalse(manager._public({'status':'queued'})['currentRenderer'])
                    self.assertFalse(manager._public({'status':'queued','renderer':'old'})['currentRenderer'])
                    other=manager.submit({**options(m),'music':False});self.assertNotEqual(first['id'],other['id'])
                    third=manager.submit({**options(m),'motion':False})
                    self.assertNotIn(third['id'],(first['id'],other['id']))
                    with self.assertRaises(KeyError):manager.file(first['id'],'video')
            finally:manager.worker.shutdown(wait=True)

    def test_existing_dollar_setting_never_reaches_new_video_or_restores_a_hidden_handle(self):
        m=model()
        with tempfile.TemporaryDirectory() as tmp:
            manager=VideoExports(tmp,lambda _:deepcopy(m))
            with patch.object(manager,'_revision',return_value='preview'),patch.object(manager,'_run') as render:
                try:
                    job=manager.submit({**options(m),'handle':False},owner='user_one')
                finally:
                    manager.worker.shutdown(wait=True)
                self.assertFalse(job['options']['amounts'])
                self.assertEqual(job['filename'],'trenchbook-trader-wrap.mp4')
                self.assertEqual(render.call_args.args[2],job['options'])

    def test_job_identifiers_and_files_cannot_escape_the_export_directory(self):
        manager=VideoExports(ROOT,lambda _:model())
        try:
            for identity in ('../.env.local','/etc/passwd','a'*36,'','00000000-0000-0000-0000-000000000000'):
                with self.subTest(identity=identity),self.assertRaises(KeyError):manager.get(identity)
        finally:manager.worker.shutdown(wait=True)

    def test_export_post_requires_same_origin_and_a_bounded_json_request(self):
        for headers in ({'Origin':'http://evil.example'},{'Origin':None},{'Host':'evil.example'},
                        {'Content-Type':'text/plain'}):
            with self.subTest(headers=headers):
                request=Request('/api/exports',options(model()),headers);request.do_POST();self.assertEqual(request.code,403)
        request=Request('/api/exports',options(model()),{'Content-Length':'4097'});request.do_POST();self.assertEqual(request.code,400)
        service=Mock();service.submit.return_value={'id':'a-job','status':'queued'}
        with patch('baglore.ui.VIDEOS',service):
            request=Request('/api/exports',options(model()));request.do_POST()
        self.assertEqual(request.code,202);service.submit.assert_called_once_with(options(model()))

    def test_export_file_supports_exact_ranges_and_download_filenames(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'film.mp4';file.write_bytes(b'0123456789')
            for range_,code,data in [(None,200,b'0123456789'),('bytes=2-5',206,b'2345'),
                                     ('bytes=-3',206,b'789'),('bytes=7-',206,b'789'),
                                     ('bytes=20-',416,b''),('bytes=5-2',416,b''),('bytes=x-y',416,b'')]:
                with self.subTest(range=range_):
                    request=Request('/api/exports/id/download',headers={'Range':range_} if range_ else {})
                    request.export_file(file,{'filename':'baglore-wallet-wrap.mp4'},'download')
                    self.assertEqual(request.code,code);self.assertEqual(request.wfile.getvalue(),data)
                    if code!=416:self.assertIn('baglore-wallet-wrap.mp4',request.response_headers['Content-Disposition'])

    def test_real_export_plan_uses_live_durations_selection_recap_and_music(self):
        m = get_wrap('aryan', editorial=False)
        m = assemble(m, [{'id': c['id'], 'value': 3, 'distinct': 3, 'fit': 1, 'copy': 'original'}
                         for c in m['cards']])
        selected = validate_options(options(m), m)
        script="""import fs from 'node:fs';import {makeVideoPlan} from './web/video-plan.js';
import {recapSelection} from './web/recap.js';import {renderCard} from './web/cards.js';
let input='';for await(const c of process.stdin)input+=c;const m=JSON.parse(input);
const cards=recapSelection(m.cards);const plan=makeVideoPlan(cards);
const state={amounts:false,handle:false,timezone:'UTC'};
const svg=cards.map((c,index)=>renderCard(c,m,state,{index,total:cards.length,chapters:cards})).join(' ');
const few=recapSelection(cards.filter(c=>['cover','fomo-toughest','summary'].includes(c.id)));
console.log(JSON.stringify({plan,svg,editedRecap:few.at(-1).values}));"""
        result=subprocess.run(['node','--input-type=module','-e',script],input=json.dumps(selected),
                              capture_output=True,text=True,cwd=ROOT,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr);result=json.loads(result.stdout)
        chapters = result['plan']['chapters']
        self.assertEqual(result['plan']['frames'], sum(c['frames'] for c in chapters))
        self.assertEqual(result['plan']['duration'], result['plan']['frames'] / 30)
        self.assertTrue(all(c['frames'] > 0 for c in chapters))
        self.assertIn('special-edition-fomo-stonk', [c['id'] for c in chapters])
        self.assertEqual(result['svg'].count('data-scrapbook="true"'),len(chapters))
        self.assertEqual([c['id'] for c in result['plan']['chapters']],m['defaultSelection'])
        self.assertEqual(chapters[0]['arrangement'], 'light')
        self.assertEqual(chapters[-1]['arrangement'], 'full')
        self.assertTrue(all(c['arrangement'] in {'light', 'full', 'sparse'} for c in chapters))
        self.assertNotIn('@_0xaryan',result['svg']);self.assertNotIn('+$425.39',result['svg'])
        self.assertEqual(result['editedRecap']['stories'],[])


if __name__=='__main__':unittest.main()
