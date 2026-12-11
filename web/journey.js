import {authFetch,startAuthentication} from './auth.js';
import {reader} from './app.js';
import {renderCard,esc} from './cards.js';
import {storyDuration} from './motion.js';
import {entryRoute} from './entry-route.js';

const $=id=>document.getElementById(id);
const screen=$('journey-screen');
const active=job=>['queued','running','waiting-for-browser'].includes(job.status);
const switchRow=(key,label,options)=>`<label class="journey-switch"><span>${label}</span><input type="checkbox" data-setting="${key}" ${options[key]?'checked':''}><span class="toggle-track" aria-hidden="true"></span></label>`;
const icon=name=>`<img class="journey-glyph" src="/assets/icons/${name}.svg" alt="">`;
const link=(to,label,primary=false)=>`<a href="${esc(to)}" data-route class="${primary?'journey-button':'journey-link'}">${label}</a>`;
const stamp='<span class="edition-stamp">EDITION ’26</span>';
const art=(name,extra='')=>`<img class="journey-art ${extra}" src="/assets/art/journey/${name}.png" alt="" aria-hidden="true">`;
let account={},me=null,currentId=null,currentSample=false,routeVersion=0,pollTimer,saveChain=Promise.resolve(),lastPreferences;
let shareType='video',autoPlay=false,loadVersion=0;
let lastRoutePath='';

async function api(path,body){
 const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),45000);
 try{
  const response=await authFetch(path,{signal:abort.signal,...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});
  const data=await response.json().catch(()=>({error:'Please try again in a moment.'}));
  if(!response.ok){const error=Error(data.error||'This could not load. Please retry.');error.code=data.code;error.status=response.status;throw error}
  return data;
 }catch(error){if(error.name==='AbortError')throw Error('This took longer than expected. Please retry.');throw error}
 finally{clearTimeout(timer)}
}
function navigate(path,{replace=false,play=false}={}){
 autoPlay=play;(replace?history.replaceState:history.pushState).call(history,null,'',path);
 void route();
}
async function refresh(){me=await api('/api/me');return me}
function draftKey(){return 'trenchbook-sources:'+me.user.id}
function readDraft(){try{return JSON.parse(localStorage.getItem(draftKey())||'{}')}catch{return{}}}
function writeDraft(value){try{localStorage.setItem(draftKey(),JSON.stringify(value))}catch{}}
function person(){return account.handle?'@'+account.handle.replace(/^@/,''):account.displayName||'This one’s yours.'}
function book(model,kind='cover',extra=''){
 const cards=model.id===reader.model?.id?reader.cards:model.defaultSelection.map(id=>model.cards.find(card=>card.id===id)).filter(Boolean);
 const card=cards.find(card=>card.kind===kind)||cards[0];
 const options=model.id===reader.model?.id?reader.options:{amounts:true,handle:true,timezone:model.period.timezone};
 const face=kind==='summary'?cards.find(row=>row.kind==='cover'):card;
 return `<div class="bound-book ${extra}" role="img" aria-label="${esc(options.handle===false?'Your':model.profile.handle+'’s')} ${kind==='summary'?'recap':'cover'}"><div class="bound-page">${renderCard(face,model,options,{index:cards.indexOf(card),total:cards.length,bookRecap:kind==='summary'?card:null})}</div><img class="bound-frame" src="/assets/art/journey/book-frame.png" alt=""></div>`;
}
function duration(){const seconds=Math.ceil(reader.cards.reduce((total,card)=>total+storyDuration(card.kind)/1000,0));return `${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}`}
function chapterCount(){return `${reader.cards.length} chapters · ${duration()}`}
function sourceNames(model){
 const names=[];if(model.profile.wallet)names.push('WALLET');
 for(const source of model.profile.links||[]){const name=source.name.split(/[ ·]/)[0].toUpperCase();if(['PUMP','FOMO'].includes(name)&&!names.includes(name))names.push(name)}
 if(model.sourceType==='fomo'&&!names.includes('FOMO'))names.push('FOMO');
 return names.join(' + ')||'PUBLIC RECORDS';
}
function banner(){return me?.user.localPreview?'<span class="local-label">LOCAL PREVIEW</span>':''}
function present(html,mode=''){
 screen.innerHTML=html;screen.className='journey-screen '+mode;
 $('journey-shell').hidden=false;$('watch-navigation').hidden=true;
 document.body.classList.remove('journey-watching');reader.hide();
 screen.focus({preventScroll:true});
}
function loading(){present('<div class="route-loading" role="status"><span class="edition-stamp">EDITION ’26</span><h1>OPENING<br>THE RECORD.</h1><p class="serif-line">One moment.</p></div>')}
function welcome(){
 present(`<section class="journey-hero welcome-hero"><div class="hero-copy">${stamp}<h1>YOUR 2026.<br>STARTS HERE.</h1><p class="hero-person">${esc(person())}</p><p class="serif-line">Add your wallet or profiles to make your first edition.</p><div class="hero-actions">${link('/create','CREATE MY TRENCHBOOK',true)}</div></div><div class="hero-visual">${art('queued-book')}</div></section>`,'welcome');
}
function form(){
 const values=readDraft();
 const fields=[['fomo','FOMO PROFILE','fomo.family/profile/your-handle'],['pump','PUMP PROFILE','pump.fun/profile/your-handle'],['wallet','SOLANA WALLET','Paste an address']];
 present(`<section class="source-stage"><div class="source-art" aria-hidden="true">${art('writing-hand','writing-art')}</div><div class="source-heading">${stamp}<h1>ADD YOUR SOURCES.</h1><p class="serif-line">Start with a wallet or profile. Add more for a fuller story.</p></div><form id="source-form" novalidate><div class="source-fields">${fields.map(([kind,label,placeholder])=>`<div class="source-row"><label for="source-${kind}">${label}<small>OPTIONAL</small></label><div class="source-input"><input id="source-${kind}" name="${kind}" value="${esc(values[kind]||'')}" placeholder="${placeholder}" maxlength="300" autocapitalize="none" autocomplete="off" spellcheck="false" aria-describedby="check-${kind}"><p id="check-${kind}" class="source-check" role="status"></p></div></div>`).join('')}</div><div class="source-note"><em>Any one is enough to start.</em><span>2026 · YEAR TO DATE</span></div><p id="form-error" class="flow-error" role="alert" ${me.limits.creationEnabled?'hidden':''}>${me.limits.creationEnabled?'':'Creation is not open for this beta yet. Your saved stories are still here.'}</p><div class="source-actions"><button class="journey-button" type="submit" ${me.limits.creationEnabled?'':'disabled'}>MAKE MY TRENCHBOOK</button>${me.wraps.length||me.jobs.length?link('/my','MY TRENCHBOOK'):''}</div><p class="mono-note">PUBLIC DATA. NO WALLET SIGNING.</p></form></section>`,'sources');
 wireForm();
}
function normalizeSource(value){value=value.trim();return /^(?:www\.)?(?:pump\.fun|fomo\.family)\/profile\//.test(value)?'https://'+value:value}
function wireForm(){
 const checked=new Map(),pending=new Map();let sending=false,requestKey=crypto.randomUUID();
 const inputs=()=>Object.fromEntries(['fomo','pump','wallet'].map(kind=>[kind,normalizeSource($('source-'+kind).value)]).filter(([,value])=>value));
 async function check(kind){
  const value=normalizeSource($('source-'+kind).value),line=$('check-'+kind);
  if(!value){checked.delete(kind);line.textContent='';line.className='source-check';return true}
  if(checked.get(kind)?.value===value)return true;
  if(pending.get(kind)?.value===value)return pending.get(kind).promise;
  line.className='source-check';line.textContent='Checking…';
  const promise=(async()=>{try{
   const result=await api('/api/me/resolve',{kind,value});
   if(normalizeSource($('source-'+kind)?.value||'')!==value)return false;
   checked.set(kind,{...result,value});line.className='source-check found';
   line.innerHTML=`${result.avatarUrl?`<img src="${esc(result.avatarUrl)}" alt="">`:icon('check')}<span>${kind==='wallet'?'ADDRESS VALID':'PROFILE FOUND'} · ${esc(result.label)}</span>`;
   return true;
  }catch(error){if($('check-'+kind)!==line)return false;line.className='source-check invalid';line.textContent=error.message;return false}
  finally{if(pending.get(kind)?.value===value)pending.delete(kind)}})();
  pending.set(kind,{value,promise});return promise;
 }
 for(const kind of ['fomo','pump','wallet']){
  $('source-'+kind).addEventListener('blur',()=>void check(kind));
  $('source-'+kind).addEventListener('input',()=>{checked.delete(kind);$('check-'+kind).textContent='';if(me.limits.creationEnabled)$('form-error').hidden=true;writeDraft(inputs());requestKey=crypto.randomUUID()});
 }
 $('source-form').addEventListener('submit',async event=>{
  event.preventDefault();if(sending)return;
  const values=inputs(),errorLine=$('form-error'),button=event.target.querySelector('[type=submit]');
  if(!Object.keys(values).length){errorLine.textContent='Add at least one public profile or a Solana wallet.';errorLine.hidden=false;$('source-fomo').focus();return}
  sending=true;button.disabled=true;button.textContent='CHECKING YOUR SOURCES…';errorLine.hidden=true;
  try{
   if(!(await Promise.all(Object.keys(values).map(check))).every(Boolean))throw Error('Check the highlighted sources and try again.');
   writeDraft(values);button.textContent='SAVING YOUR PLACE…';
   const job=await api('/api/me/jobs',{...values,timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC',requestKey});
   navigate('/creating/'+job.id);
  }catch(error){if($('form-error')===errorLine){errorLine.textContent=error.message;errorLine.hidden=false}}
  finally{sending=false;if(button.isConnected){button.disabled=false;button.textContent='MAKE MY TRENCHBOOK'}}
 });
}
function jobSources(job){return Object.entries(job.inputs||{}).filter(([name,value])=>['pump','fomo','wallet'].includes(name)&&value).map(([name,value])=>`<span>${name.toUpperCase()} · ${esc(value.split('/').filter(Boolean).pop())}</span>`).join('')}
const stageNames=['FINDING YOUR PROFILES','READING YOUR HISTORY','BRINGING YOUR MOMENTS TOGETHER','CHOOSING YOUR CHAPTERS','GETTING YOUR STORY READY'];
function stageIndex(phase){return({resolving:0,pump:1,fomo:1,wallet:1,enriching:2,assembling:2,editing:3,complete:4})[phase]??0}
function showJob(job){
 if(job.status==='complete'&&job.wrapId){navigate('/ready/'+job.wrapId,{replace:true});return}
 if(!active(job)){recovery(job);return}
 const queued=job.status==='queued';const index=stageIndex(job.phase);
 present(`<section class="journey-hero progress-hero ${queued?'queue-hero':''}"><div class="hero-copy">${stamp}<h1>${queued?'YOUR BOOK<br>IS IN LINE.':'FINDING<br>YOUR MOMENTS.'}</h1>${queued?`<p class="hero-person">${job.ahead?`${job.ahead===1?'One wrap':job.ahead+' wraps'} ahead of you.`:'You’re next in line.'}</p><p class="serif-line">Your place is saved. You can come back anytime.</p><div class="job-sources">${jobSources(job)}</div>`:`<p class="serif-line">The wins, the scars, the people in between.</p><div class="progress-reading"><progress max="100" value="${Math.min(99,Math.max(0,job.progress||0))}" aria-label="Preparing your story"></progress><span>${String(index+1).padStart(2,'0')} / 05</span></div><ol class="creation-stages">${stageNames.map((name,i)=>`<li class="${i<index?'done':i===index?'now':''}">${icon(i<index?'check':i===index?'arrow-right':'clock')}<span>${i<index?['PROFILES FOUND','TRADING HISTORY READ','MOMENTS BROUGHT TOGETHER','CHAPTERS CHOSEN'][i]:name}</span></li>`).join('')}</ol>`}<div class="progress-actions">${link('/my','BACK TO MY TRENCHBOOK',true)}<p class="serif-line small">Your progress is saved.</p></div></div><div class="hero-visual">${art(queued?'queued-book':'progress-book')}</div></section>`,'creating');
}
function recovery(job){
 const messages={
  'authentication-required':['WE COULDN’T READ<br>THIS PROFILE.','Your profile couldn’t be reached right now.'],
  'rate-limited':['A LITTLE BREATHING<br>ROOM.','The data provider is busy. Come back shortly and try again.'],
  'insufficient-data':['A FEW MORE<br>CHAPTERS TO WRITE.','There isn’t enough supported activity to make a story yet. Add another source or try a different profile.'],
  interrupted:['LET’S PICK UP<br>WHERE WE LEFT OFF.','Your story paused before it finished. Your sources are saved, ready to try again.'],
  failed:['YOUR STORY<br>HIT A PAUSE.','We couldn’t finish this edition. Try again, or come back a little later.']
 };
 const [title,description]=messages[job.status]||messages.failed;
 const providerIssue=job.status==='authentication-required';
 if(job.inputs)writeDraft(job.inputs);
 present(`<section class="journey-hero recovery-hero ${providerIssue?'provider-recovery':''}"><div class="hero-copy">${providerIssue?`<span class="edition-stamp">${['fomo','pump'].includes(job.phase)?job.phase.toUpperCase():'PROFILES'}</span>`:stamp}<h1>${title}</h1><p class="serif-line">${description}</p>${providerIssue?'<p class="recovery-explanation">Your links are saved. Try again or update the profile.</p>':''}<div class="job-sources">${jobSources(job)}</div><div class="hero-actions">${providerIssue?'<button id="retry-story" class="journey-button">TRY AGAIN</button>'+link('/create','EDIT PROFILES'):link('/create','EDIT SOURCES & RETRY',true)}${link('/my','BACK TO MY TRENCHBOOK')}</div><p id="recovery-error" class="flow-error" role="alert" hidden></p><p class="mono-note">Your saved editions are still here.</p></div><div class="hero-visual">${art('recovery-book')}</div></section>`,'recovery');
 $('retry-story')?.addEventListener('click',async event=>{event.target.disabled=true;try{const next=await api('/api/me/jobs',{...job.inputs,requestKey:crypto.randomUUID()});navigate('/creating/'+next.id)}catch(error){$('recovery-error').textContent=error.message;$('recovery-error').hidden=false;event.target.disabled=false}});
}
async function loadEdition(id,isSample=false){
 if(isSample&&!me.user.localPreview){const error=Error('This edition is not saved to your account.');error.status=404;throw error}
 if(currentId===id&&reader.model)return;
 const version=++loadVersion;
 const [model,preferences]=await Promise.all([api(isSample?'/api/wraps/'+encodeURIComponent(id):'/api/me/wraps/'+encodeURIComponent(id)),isSample?{}:api('/api/me/wraps/'+encodeURIComponent(id)+'/preferences')]);
 if(version!==loadVersion)return;
 await reader.mount(model,preferences);currentId=id;currentSample=isSample;lastPreferences=JSON.stringify(reader.options);
}
function ready(){
 const model=reader.model;
 present(`<section class="journey-hero ready-hero"><div class="hero-copy">${stamp}<h1>YOUR 2026.<br>READY TO PLAY.</h1><p class="hero-person">${esc(model.profile.handle)} · 2026</p><p class="serif-line">${chapterCount()}</p><p class="source-strip">${esc(sourceNames(model))}</p><div class="hero-actions">${link('/watch/'+currentId,icon('play')+'PLAY MY TRENCHBOOK',true)}${link('/my','MY WRAPS')}</div><p class="serif-line small">Sound on when you press play.</p>${model.coverage.closingSnapshotAvailable===false?'<p class="coverage-note">Some balance history was unavailable. Your story keeps the supported moments. <button id="ready-coverage" class="journey-link">SEE COVERAGE</button></p>':''}${currentSample?'<p class="mono-note">A SAMPLE EDITION · YOURS STARTS WITH YOUR SOURCES.</p>':''}</div><div class="hero-visual">${book(model)}</div></section>`,'ready');
 $('ready-coverage')?.addEventListener('click',()=>reader.receipt(true));
}
async function library(version){
 const latest=me.wraps[0],jobs=me.jobs.filter(job=>active(job)||!['complete'].includes(job.status));
 const videoRows=me.exports.filter((job,index,all)=>!all.slice(0,index).some(previous=>previous.wrapId===job.wrapId&&previous.status===job.status));
 if(!latest&&!jobs.length){welcome();return}
 if(latest)await loadEdition(latest.id);
 if(version!==routeVersion)return;
 const recent=videoRows[0],pending=jobs[0];
 present(`<section class="library-stage"><div class="library-top"><h1>MY<br>TRENCHBOOK.</h1>${link('/create','CREATE ANOTHER WRAP')}</div><p class="library-byline">${esc(latest?.profile.handle||person())} <em>Your editions, on record.</em></p>${latest?`<div class="library-feature"><img class="library-statue" src="/assets/art/core/oracle.png" alt=""><div class="library-edition">${stamp}<h2>YOUR 2026</h2><p class="mono-note">${reader.cards.length} CHAPTERS · ${esc(latest.period.label)}</p><div class="library-actions">${link('/watch/'+latest.id,icon('play')+'PLAY AGAIN',true)}${link('/share/'+latest.id,icon('share-network')+'SHARE')}</div></div><a class="library-book" href="/ready/${latest.id}" data-route aria-label="Open your latest edition">${book(reader.model)}</a></div>`:`<div class="library-feature"><div class="library-empty"><p class="serif-line">${active(pending)?'Your next edition is on its way.':'Your book needs another look.'}</p>${link('/creating/'+pending.id,active(pending)?'VIEW PROGRESS':'PICK UP YOUR STORY',true)}</div><div class="library-book">${art(active(pending)?'queued-book':'recovery-book')}</div></div>`}<div class="library-bottom">${recent?`<div class="library-downloads"><a href="/export/${recent.id}" data-route>${icon('film-strip')}<strong>YOUR 2026 VIDEO</strong><span>${recent.status==='complete'?'DOWNLOAD':['failed','interrupted'].includes(recent.status)?'TRY AGAIN':'IN THE MAKING'} ${icon(recent.status==='complete'?'download-simple':'arrow-right')}</span></a></div>`:''}<div class="library-tools">${pending?link('/creating/'+pending.id,active(pending)?'VIEW PROGRESS':'RESUME STORY'):''}<button id="open-archive" class="journey-link">ALL EDITIONS & DOWNLOADS</button></div></div></section>`,'library');
 $('open-archive').addEventListener('click',openArchive);
 if(jobs.some(active)||me.exports.some(job=>!['complete','failed','interrupted'].includes(job.status)))schedule(()=>route(),4500);
}
function openArchive(){
 const editions=me.wraps.map(row=>`<a class="archive-row" href="/ready/${row.id}" data-route><span><strong>${esc(row.profile.handle)}</strong><small>${row.chapters} chapters · ${esc(row.period.label)}</small></span>${icon('arrow-right')}</a>`).join('');
 const videos=me.exports.map(job=>`<a class="archive-row" href="/export/${job.id}" data-route><span><strong>${esc(me.wraps.find(row=>row.id===job.wrapId)?.profile.handle||'Your 2026 video')}</strong><small>${job.status==='complete'?'Ready to download':['failed','interrupted'].includes(job.status)?'Export paused · try again':'Preparing your video'} · ${esc(new Date(job.createdAt).toLocaleDateString())}</small></span>${icon(job.status==='complete'?'download-simple':'arrow-right')}</a>`).join('');
 const jobs=me.jobs.filter(job=>job.status!=='complete').map(job=>`<a class="archive-row" href="/creating/${job.id}" data-route><span><strong>${active(job)?'Your next edition':'An edition needs another look'}</strong><small>${active(job)?'View progress':'Edit sources & retry'}</small></span>${icon('arrow-right')}</a>`).join('');
 $('library-archive-content').innerHTML=`${editions?'<h3>Your editions</h3>'+editions:''}${videos?'<h3>Saved videos</h3>'+videos:''}${jobs?'<h3>In progress</h3>'+jobs:''}`;
 $('library-dialog').showModal();
}
function watch(play=false){
 screen.innerHTML='';$('journey-shell').hidden=true;$('watch-navigation').hidden=false;
 document.body.classList.add('journey-watching');reader.show();
 $('menu-share').href='/share/'+currentId;
 $('menu-motion').textContent=reader.options.motion?'Pause animations':'Play animations';
 if(play)reader.play();
}
function finale(){
 present(`<section class="finale-stage">${stamp}<h1>YOUR YEAR.<br>ON RECORD.</h1><p class="serif-line">${reader.options.handle?'The full story of '+esc(reader.model.profile.handle)+'’s 2026 onchain trading.':'Your 2026 onchain trading story.'}</p>${book(reader.model,'summary')}<p class="completion-rule">${String(reader.cards.length).padStart(2,'0')} / ${String(reader.cards.length).padStart(2,'0')} · STORY COMPLETE</p>${link('/share/'+currentId,'SHARE MY YEAR',true)}<div class="finale-links">${link('/watch/'+currentId,'REPLAY')}${link('/my','MY TRENCHBOOK')}</div></section>`,'finale');
}
function share(){
 const model=reader.model,options=reader.options;
 const preview=shareType==='x'?`<div class="x-preview">${reader.summary()}</div>`:shareType==='moment'?`<div class="moment-preview">${reader.preview(reader.cards[reader.index],reader.index)}</div>`:book(model,'summary');
 present(`<section class="share-stage"><h1 class="share-heading">${link('/finale/'+currentId,icon('arrow-left')+'<span class="sr-only">Back to my story</span>')}SHARE YOUR YEAR</h1><div class="share-layout"><div class="share-preview">${preview}</div><div class="share-settings"><div class="share-tabs" role="tablist" aria-label="Share format">${[['video','play','VIDEO'],['x','arrow-square-out','X SUMMARY'],['moment','stack','ONE MOMENT']].map(([value,glyph,label])=>`<button role="tab" aria-selected="${shareType===value}" data-format="${value}" class="${shareType===value?'selected':''}">${icon(glyph)}<span>${label}</span></button>`).join('')}</div><div class="share-switches">${[['amounts','SHOW DOLLAR AMOUNTS'],['handle','SHOW MY HANDLE']].map(([key,label])=>switchRow(key,label,options)).join('')}</div>${shareType==='moment'?`<label class="moment-picker">CHOOSE A MOMENT<select id="share-moment">${reader.cards.map((card,index)=>`<option value="${index}" ${reader.index===index?'selected':''}>${index+1}. ${esc(card.title)}</option>`).join('')}</select></label>`:''}<p class="share-duration serif-line">${shareType==='video'?`${chapterCount()} · ${options.music?'With music':'Without music'}`:shareType==='x'?'Your year in one frame · 1600 × 900':'One chapter, on record · 1080 × 1920'}</p><p id="share-error" class="flow-error" role="alert" hidden></p><button id="create-export" class="journey-button">${shareType==='video'?'CREATE VIDEO':shareType==='x'?'CREATE X SUMMARY':'CREATE MOMENT'}</button><button id="share-edit" class="journey-link">EDIT MOMENTS</button>${shareType==='video'?'<button id="share-playback" class="journey-link playback-options">MUSIC & MOTION</button>':''}<p id="preferences-status" class="preference-status" role="status"></p></div></div></section>`,'sharing');
 screen.querySelectorAll('[data-format]').forEach(button=>button.addEventListener('click',()=>{shareType=button.dataset.format;share()}));
 screen.querySelectorAll('[data-setting]').forEach(input=>input.addEventListener('change',()=>{reader.setOptions({[input.dataset.setting]:input.checked});share()}));
 $('share-moment')?.addEventListener('change',event=>{reader.go(Number(event.target.value));reader.hide();share()});
 $('share-edit').addEventListener('click',reader.openMoments);
 $('share-playback')?.addEventListener('click',()=>{const options=reader.options;$('playback-dialog-content').innerHTML=switchRow('music','INCLUDE MUSIC',options)+switchRow('motion','ANIMATE CARDS',options);$('playback-dialog').showModal()});
 $('create-export').addEventListener('click',createExport);
}
async function persistPreferences(){
 if(!reader.model||currentSample)return;
 const settings=reader.options,key=JSON.stringify(settings),id=currentId;
 if(key===lastPreferences)return;
 const save=saveChain.catch(()=>{}).then(()=>api('/api/me/wraps/'+encodeURIComponent(id)+'/preferences',settings));
 saveChain=save;
 try{await save;if(currentId===id){lastPreferences=key;const status=$('preferences-status');if(status)status.textContent='Your sharing choices are saved.'}}
 catch(error){if(currentId===id){const status=$('preferences-status');if(status){status.classList.add('flow-error');status.textContent='Your choices couldn’t save. Retry before exporting.'}}throw error}
}
async function createExport(){
 const button=$('create-export');button.disabled=true;button.textContent='GETTING IT READY…';$('share-error').hidden=true;
 try{
  await persistPreferences();await saveChain;
  if(shareType==='video'){
   if(reader.cards.reduce((sum,card)=>sum+storyDuration(card.kind),0)>300000)throw Error('Choose fewer moments for a video under five minutes.');
   const job=await api('/api/me/exports',reader.snapshot);navigate('/export/'+job.id);
  }else{
   navigate('/export/image?wrap='+encodeURIComponent(currentId)+'&format='+shareType+'&card='+encodeURIComponent(reader.cards[reader.index].id));
  }
 }catch(error){if($('share-error')){$('share-error').textContent=error.message;$('share-error').hidden=false;button.disabled=false;button.textContent=shareType==='video'?'CREATE VIDEO':'TRY AGAIN'}}
}
let mediaUrl=null,mediaPoster=null,mediaJob=null;
function clearMedia(){if(mediaUrl)URL.revokeObjectURL(mediaUrl);if(mediaPoster)URL.revokeObjectURL(mediaPoster);mediaUrl=null;mediaPoster=null;mediaJob=null}
async function authorizedMedia(path){const response=await authFetch(path);if(!response.ok)throw Error('The download couldn’t load. Please retry.');return URL.createObjectURL(await response.blob())}
function exportCaption(options=reader.options){if(shareType==='moment')return reader.caption();return `${options.handle?reader.model.profile.handle+' · ':''}My 2026, on record. #Trenchbook`}
function readyToShare({url,filename,video=false,poster='',options=reader.options}){
 present(`<section class="export-stage"><div class="export-heading">${stamp}<h1>READY<br>TO SHARE.</h1><p class="serif-line">Your year, ready for the timeline.</p></div><div class="export-layout"><div class="export-preview ${video?'':'image-export-preview'}">${video?`<div class="bound-book"><div class="bound-page"><video id="finished-video" controls playsinline preload="metadata" src="${esc(url)}" ${poster?`poster="${esc(poster)}"`:''} aria-label="Your full wrap video"></video><button id="preview-play" class="preview-play" aria-label="Play exported video">${icon('play')}</button></div><img class="bound-frame" src="/assets/art/journey/book-frame.png" alt=""></div>`:`<img src="${esc(url)}" alt="Your exported ${shareType==='x'?'X summary':'moment'}">`}</div><div class="export-actions">${video?`<p class="export-saved serif-line">${icon('check')}Your video is saved in My Trenchbook.</p>`:''}<p class="mono-note">${video?'1080 × 1920 · MP4 · '+(options.music?'WITH MUSIC':'WITHOUT MUSIC'):shareType==='x'?'1600 × 900 · PNG':'1080 × 1920 · PNG'}</p><a class="journey-button" href="${esc(url)}" download="${esc(filename)}">${icon('download-simple')}DOWNLOAD ${video?'VIDEO':'IMAGE'}</a><button id="export-copy" class="journey-link">${icon('copy')}COPY CAPTION</button><label class="caption-label sr-only" for="export-caption">A caption to go with it</label><textarea id="export-caption" readonly rows="2">${esc(exportCaption(options))}</textarea><div class="export-links">${link('/my','MY TRENCHBOOK')}${link('/share/'+currentId,'CHANGE OPTIONS')}</div></div></div></section>`,'export-ready');
 const videoElement=$('finished-video'),playButton=$('preview-play');
 if(videoElement&&playButton){playButton.addEventListener('click',()=>void videoElement.play().catch(()=>reader.toast('Press play on the video to try again.')));videoElement.addEventListener('play',()=>{playButton.hidden=true});videoElement.addEventListener('pause',()=>{playButton.hidden=false})}
 $('export-copy').addEventListener('click',async()=>{try{await navigator.clipboard.writeText($('export-caption').value);reader.toast('Caption copied')}catch{$('export-caption').focus();$('export-caption').select();reader.toast('Select and copy your caption')}});
}
async function exportView(job,version){
 if(job.wrapId)await loadEdition(job.wrapId,!job.wrapId.startsWith('book-'));
 if(version!==routeVersion)return;
 if(job.status==='complete'){
  if(mediaJob!==job.id){clearMedia();[mediaUrl,mediaPoster]=await Promise.all([authorizedMedia(job.videoUrl),authorizedMedia(job.posterUrl).catch(()=>null)]);mediaJob=job.id}
  if(version!==routeVersion)return;
  shareType='video';readyToShare({url:mediaUrl,filename:job.filename,video:true,poster:mediaPoster||'',options:job.options});return;
 }
 if(['failed','interrupted'].includes(job.status)){
  present(`<section class="journey-hero recovery-hero"><div class="hero-copy">${stamp}<h1>LET’S GIVE IT<br>ANOTHER TAKE.</h1><p class="serif-line">The video didn’t finish. Your story and sharing choices are saved.</p><div class="hero-actions">${link('/share/'+currentId,'TRY THE EXPORT AGAIN',true)}${link('/my','MY TRENCHBOOK')}</div></div><div class="hero-visual">${art('recovery-book')}</div></section>`,'recovery');return;
 }
 const names={queued:'Your video is in line.',preparing:'Preparing your cards.',rendering:'Animating your story.',soundtrack:'Adding your soundtrack.'};
 present(`<section class="journey-hero progress-hero"><div class="hero-copy">${stamp}<h1>YOUR YEAR.<br>IN THE MAKING.</h1><p class="serif-line">${names[job.phase]||'Getting your video ready.'}</p><div class="progress-reading"><progress max="100" value="${job.progress||0}" aria-label="Video progress"></progress><span>${job.progress||0}%</span></div><p class="mono-note">THE SAME CHAPTERS. THE SAME MUSIC. READY TO GO.</p><div class="hero-actions">${link('/my','BACK TO MY TRENCHBOOK',true)}</div><p class="serif-line small">Your export will be waiting here.</p></div><div class="hero-visual">${book(reader.model,'summary')}</div></section>`,'exporting');
 schedule(async()=>{try{await exportView(await api('/api/me/exports/'+job.id),version)}catch{connectionError('/export/'+job.id)}},1500);
}
function connectionError(path){
 present(`<section class="route-error">${stamp}<h1>THE RECORD<br>COULDN’T OPEN.</h1><p class="serif-line">Check your connection and try again. Your saved editions are still here.</p><div class="hero-actions">${link(path,'TRY AGAIN',true)}${link('/my','MY TRENCHBOOK')}</div></section>`,'recovery');
}
function schedule(callback,delay){clearTimeout(pollTimer);pollTimer=setTimeout(()=>{if(!document.hidden)void callback();else schedule(callback,delay)},delay)}
async function route(){
 const version=++routeVersion;clearTimeout(pollTimer);reader.hide();document.querySelectorAll('video').forEach(video=>video.pause());
 const routePath=location.pathname+location.search;
 if(routePath!==lastRoutePath){window.scrollTo(0,0);lastRoutePath=routePath}
 const parts=location.pathname.split('/').filter(Boolean),page=parts[0]||'home',id=parts[1];
 const play=autoPlay;autoPlay=false;
 try{
  if(!me)return;await refresh();if(version!==routeVersion)return;
  const entry=entryRoute(location.pathname);
  if(entry!==location.pathname){navigate(entry,{replace:true});return}
  if(page==='my'){await library(version);return}
  if(page==='create'){form();return}
  if(page==='creating'){
   const job=await api('/api/me/jobs/'+encodeURIComponent(id));if(version!==routeVersion)return;showJob(job);
   if(active(job))schedule(()=>route(),1800);return;
  }
  if(page==='export'){
   if(id==='image'){
    const query=new URL(location.href).searchParams,wrap=query.get('wrap');shareType=query.get('format')==='x'?'x':'moment';
    await loadEdition(wrap,!wrap?.startsWith('book-'));if(version!==routeVersion)return;
    const card=query.get('card');if(card){const index=reader.cards.findIndex(row=>row.id===card);if(index<0)throw Error('This moment is no longer selected.');reader.go(index);reader.hide()}
    loading();const result=await reader.createImage(shareType==='x');if(version!==routeVersion)return;
    clearMedia();mediaUrl=URL.createObjectURL(result.blob);readyToShare({url:mediaUrl,filename:result.filename});
   }else await exportView(await api('/api/me/exports/'+encodeURIComponent(id)),version);
   return;
  }
  if(['sample','ready','watch','finale','share'].includes(page)&&id){
   const isSample=!id.startsWith('book-');if(isSample&&!['aryan','frankdegods'].includes(id))throw Error('Unknown sample');
   await loadEdition(id,isSample);if(version!==routeVersion)return;
   if(page==='watch'||page==='sample'){watch(play);return}
   if(page==='ready'){ready();return}
   if(page==='finale'){finale();return}
   if(page==='share'){const mode=new URL(location.href).searchParams.get('format');if(['moment','video','x'].includes(mode))shareType=mode;share();return}
  }
  navigate('/my',{replace:true});
 }catch(error){if(version!==routeVersion)return;if(error.status===404){present(`<section class="route-error">${stamp}<h1>THIS EDITION<br>ISN’T HERE.</h1><p class="serif-line">It may belong to another account, or the link may be incomplete.</p>${link('/my','MY TRENCHBOOK',true)}</section>`)}else connectionError(location.pathname)}
}

// Route links stay ordinary links, so opening a new tab still works.
document.addEventListener('click',event=>{
 const anchor=event.target.closest('a[data-route]');
 if(!anchor||event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
 event.preventDefault();document.querySelectorAll('dialog[open]').forEach(dialog=>dialog.close());
 const path=anchor.getAttribute('href');navigate(path,{play:path.startsWith('/watch/')});
});
window.addEventListener('popstate',()=>void route());
$('watch-back').addEventListener('click',()=>navigate('/my'));
$('watch-share').addEventListener('click',()=>navigate('/share/'+currentId+'?format=moment'));
$('watch-receipt').addEventListener('click',()=>reader.receipt());
$('watch-more').addEventListener('click',()=>{reader.pause();$('story-menu').showModal()});
$('menu-moments').addEventListener('click',()=>{$('story-menu').close();reader.openMoments()});
$('menu-about').addEventListener('click',()=>{$('story-menu').close();reader.receipt(true)});
$('menu-motion').addEventListener('click',()=>{reader.setOptions({motion:!reader.options.motion});$('story-menu').close();watch()});
document.addEventListener('story-complete',()=>navigate('/finale/'+currentId));
document.addEventListener('story-preferences',()=>{void persistPreferences().catch(()=>reader.toast('Your sharing choices couldn’t save. Please retry.'));if(location.pathname.startsWith('/share/'))share()});
$('playback-dialog-content').addEventListener('change',event=>{const key=event.target.dataset.setting;if(key)reader.setOptions({[key]:event.target.checked})});
$('playback-done').addEventListener('click',()=>$('playback-dialog').close());
$('playback-dialog').addEventListener('close',()=>$('share-playback')?.focus({preventScroll:true}));
$('library-dialog').addEventListener('close',()=>$('open-archive')?.focus({preventScroll:true}));
$('journey-account').append($('account-controls'));
$('journey-date').textContent=new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',year:'numeric'}).format(new Date()).toUpperCase();
$('local-account').addEventListener('click',()=>reader.toast('Local preview · saved only in this project'));
void startAuthentication({
 async onSignedIn(value={}){
  account=value;loading();
  try{
   await refresh();$('local-account').hidden=!me.user.localPreview;
   if(account.userId&&account.userId!==me.user.id)throw Error('Your signed-in account could not be verified. Please sign in again.');
   $('journey-account').dataset.local=String(me.user.localPreview);
   await route();
  }catch{connectionError('/my')}
 },
 onSignedOut(){++routeVersion;++loadVersion;clearTimeout(pollTimer);reader.clear();clearMedia();me=null;currentId=null;lastPreferences=null;$('journey-shell').hidden=true;$('watch-navigation').hidden=true;document.body.classList.remove('journey-watching')}
});
