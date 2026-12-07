"""Build an editable five-card music prototype from the verified personal wrap."""
import base64
import hashlib
import json
import mimetypes
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'web/prototypes/scored-wrap/composition'
NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', NS)
BEAT = 60 / 104
STARTS = [0, 8*BEAT, 16*BEAT, 32*BEAT, 40*BEAT]
END = 48*BEAT


def build():
    candidates = list((Path.home()/'.npm/_npx').glob('*/node_modules/hyperframes/package.json'))
    cli = next((p for p in candidates if json.loads(p.read_text())['version']=='0.10.15'),None)
    if cli is None:
        raise SystemExit('Run npx --yes hyperframes@0.10.15 --help first.')
    rows = json.loads(subprocess.check_output(['node', str(ROOT/'scripts/render_scored_cards.mjs'), str(cli)]))
    (DEST/'assets/fonts').mkdir(parents=True,exist_ok=True)
    (DEST/'compositions').mkdir(exist_ok=True)
    for name in ('BarlowCondensed-ExtraBold.ttf','DM-Sans.ttf','OFL-Barlow.txt','OFL-DM-Sans.txt'):
        shutil.copyfile(ROOT/'web/assets/fonts'/name,DEST/'assets/fonts'/name)
    gsap=cli.parent/'dist/vendor/npm/gsap@3.14.2/dist/gsap.min.js'
    shutil.copyfile(gsap,DEST/'assets/gsap.min.js')
    model_path=ROOT/'outputs/baglore-aryan-perplexity-2026-12-06/after.json'
    model=json.loads(model_path.read_text())
    scenes=[]
    for i,row in enumerate(rows):
        svg=ET.fromstring(row['svg'])
        # Slightly stronger secondary ink and 28px minimum exported type for video.
        # Remove fallback initials covered by verified embedded photos/logos.
        for parent in svg.iter():
            for child in list(parent):
                if child.get('data-copy-skip')=='true':
                    parent.remove(child)
        # The footer counts this five-moment prototype; data and source labels stay intact.
        for node in svg.findall(f'.//{{{NS}}}text'):
            if node.get('fill')=='#654578':
                node.set('fill','#5D406F')
            if float(node.get('font-size','14'))<14:
                node.set('font-size','14')
            if node.get('y')=='936' and node.get('text-anchor')=='end':
                node.text=f'{i+1:02} / 05'
            if row['id']=='fomo-thesis' and 450<=float(node.get('y','0'))<620:
                node.set('data-score-role','quote')
        for node in svg.findall(f'.//{{{NS}}}image'):
            href=node.get('href','')
            if not href.startswith('/assets/'):
                raise ValueError('Artwork must come from the verified local asset cache')
            image_path=ROOT/'web'/href.lstrip('/')
            mime=mimetypes.guess_type(image_path.name)[0]
            node.set('href',f'data:{mime};base64,'+base64.b64encode(image_path.read_bytes()).decode())
        svg.set('width','1080');svg.set('height','1920')
        identity='card-'+str(i+1)
        svg.set('id',identity+'-art')
        if i in (0,2):
            svg.set('data-hold','Intentional reading hold for the personal introduction or full authored thesis.')
        start=STARTS[i]
        local=.28 if i else 0
        clip_start=start-local
        finish=STARTS[i+1] if i<4 else END
        duration=finish-clip_start
        primary_time=local+(2*BEAT if i in (1,3) else 2.5*BEAT if i==2 else BEAT)
        # The longest quote has over seven seconds fully readable before transition.
        script=f'''
window.__timelines=window.__timelines||{{}};
var tl=gsap.timeline({{paused:true}});
var scope='#{identity}-art';
var nodes=Array.from(document.querySelectorAll(scope+' [data-motion]'));
var headers=Array.from(document.querySelectorAll(scope+'>text:not([data-motion])'));
headers.forEach((el,j)=>tl.from(el,{{opacity:0,duration:.32,ease:'sine.out'}},{local+.1}+j*.025));
nodes.filter(el=>!el.parentElement.closest('[data-motion]')).forEach((el,j)=>{{
 var role=el.dataset.motion, quote=el.dataset.scoreRole==='quote';
 var at={local+.36}, vars={{opacity:0,duration:.42,ease:'power2.out'}};
 if(role==='headline'){{at={local+.12}+Number(el.dataset.order||0)*.09;vars={{opacity:0,y:22,duration:.52,ease:'expo.out'}};}}
 else if(role==='metric'){{at={primary_time};vars={{opacity:0,scale:.89,transformOrigin:'left center',duration:.48,ease:'back.out(1.25)'}};}}
 else if(quote){{at={local+.68};vars={{opacity:0,y:8,duration:.62,ease:'sine.out'}};}}
 else if(role==='badge'){{at={local+.52};vars={{opacity:0,x:-10,duration:.4,ease:'power3.out'}};}}
 else if(role==='hero'){{at={local+.42};vars={{opacity:0,scale:.92,transformOrigin:'center',duration:.55,ease:'back.out(1.15)'}};}}
 tl.from(el,vars,at);
}});
window.__timelines['{identity}']=tl;
'''
        scene=f'''<template id="{identity}-template">
<div id="root" data-composition-id="{identity}" data-width="1080" data-height="1920">
<style>
@font-face{{font-family:'Baglore Display';src:url('assets/fonts/BarlowCondensed-ExtraBold.ttf');font-weight:800}}
@font-face{{font-family:'Baglore Sans';src:url('assets/fonts/DM-Sans.ttf');font-weight:100 900}}
#root{{width:1080px;height:1920px;overflow:hidden;background:{'#29113F' if i<2 else '#E9F665' if i==4 else '#C9AFF5'};}}
svg{{display:block;}}
</style>
{ET.tostring(svg,encoding='unicode')}
<script src="assets/gsap.min.js"></script><script>{script}</script>
</div></template>'''
        (DEST/f'compositions/{identity}.html').write_text(scene)
        scenes.append({'id':identity,'cardId':row['id'],'title':row['title'],
                       'start':start,'clipStart':clip_start,'duration':duration,
                       'heroReveal':clip_start+primary_time})
    hosts='\n'.join(f'<div id="shot-{i+1}" class="clip" data-composition-id="{s["id"]}" data-composition-src="compositions/{s["id"]}.html" data-start="{s["clipStart"]:.9f}" data-duration="{s["duration"]:.9f}" data-track-index="{i+1}" data-track-kind="graphics"></div>' for i,s in enumerate(scenes))
    transitions='\n'.join(f"tl.from('#shot-{i+1}',{{opacity:0,duration:.28,ease:'sine.inOut'}},{s['clipStart']:.9f});" for i,s in enumerate(scenes) if i)
    html=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Your Baglore · scored prototype</title>
<style>html,body{{margin:0;width:1080px;height:1920px;overflow:hidden;background:#29113F;}}.clip{{position:absolute;inset:0;width:1080px;height:1920px;}}#film{{position:relative;width:1080px;height:1920px;overflow:hidden;}}{''.join(f'#shot-{i+1}{{z-index:{i+1};}}' for i in range(5))}</style>
</head><body><div id="film" data-composition-id="baglore-score" data-start="0" data-duration="{END:.9f}" data-width="1080" data-height="1920" data-fps="30">
{hosts}
<audio id="score" class="clip" src="assets/score.wav" data-start="0" data-duration="{END:.9f}" data-track-index="6" data-track-kind="audio" data-volume="1"></audio>
</div><script src="assets/gsap.min.js"></script><script>window.__timelines=window.__timelines||{{}};var tl=gsap.timeline({{paused:true}});{transitions}window.__timelines['baglore-score']=tl;</script></body></html>'''
    (DEST/'index.html').write_text(html)
    (DEST/'edit.json').write_text(json.dumps({'duration':END,'bpm':104,'beat':BEAT,
       'sourceSha256':hashlib.sha256(model_path.read_bytes()).hexdigest(),
       'model':model['editorial']['model'],'profile':model['profile']['handle'],
       'sourcePeriod':model['period'],'scenes':scenes},indent=2)+'\n')
    print(f'Built {len(scenes)} source-backed scenes, {END:.3f}s at 104 BPM.')


if __name__=='__main__':
    build()
