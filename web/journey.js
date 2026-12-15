import {authFetch,startAuthentication} from './auth.js';
import {reader} from './app.js';
import {renderCard,esc} from './cards.js';
import {storyDuration} from './motion.js';
import {entryRoute,publicPage} from './entry-route.js';
import {showYearbook,hideYearbook} from './yearbook.js';
import {editionTitle} from './edition-title.js';

const $=id=>document.getElementById(id);
const screen=$('journey-screen');
const active=job=>['queued','running','waiting-for-browser'].includes(job.status);
const icon=name=>`<img class="journey-glyph" src="/assets/icons/${name}.svg" alt="">`;
const link=(to,label,primary=false)=>`<a href="${esc(to)}" data-route class="${primary?'journey-button':'journey-link'}">${label}</a>`;
const stamp='<span class="edition-stamp">EDITION ’26</span>';
const art=(name,extra='')=>`<img class="journey-art ${extra}" src="/assets/art/journey/${name}.png" alt="" aria-hidden="true">`;
let account={},me=null,currentId=null,currentSample=false,routeVersion=0,pollTimer,saveChain=Promise.resolve(),lastPreferences;
let autoPlay=false,loadVersion=0;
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
 return `<div class="bound-book ${extra}" role="img" aria-label="${esc(options.handle===false?'Your':model.profile.handle+'’s')} ${kind==='summary'?'recap':'cover'}"><div class="bound-page">${renderCard(card,model,options,{index:cards.indexOf(card),total:cards.length,chapters:cards})}</div><img class="bound-frame" src="/assets/art/journey/book-frame.png" alt=""></div>`;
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
function annual(options){
 $('journey-shell').hidden=true;$('watch-navigation').hidden=true;
 document.body.classList.remove('journey-watching');reader.hide();
 showYearbook({account:me?account:null,...options});
}
function present(html,mode=''){
 hideYearbook();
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
 const version=routeVersion;
 annual({forming:true,formOptions:{
  draft:readDraft(),save:writeDraft,enabled:me.limits.creationEnabled,
  resolve:input=>api('/api/me/resolve',input),
  async submit(inputs){
   const job=await api('/api/me/jobs',inputs);
   if(version===routeVersion)navigate('/creating/'+job.id);
  }
 }});
}
function jobSources(job){
 return Object.entries(job.inputs||{}).filter(([key])=>['pump','fomo','wallet'].includes(key))
  .map(([key,value])=>`<span>${key.toUpperCase()} · ${esc(value.split(/[?#]/)[0].split('/').filter(Boolean).pop())}</span>`).join('');
}
function showJob(job){
 if(job.status==='complete'&&job.wrapId){navigate('/ready/'+job.wrapId,{replace:true});return}
 if(!active(job)){recovery(job);return}
 annual({job});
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
 present(`<section class="library-stage"><div class="library-top"><h1>MY<br>TRENCHBOOK.</h1>${link('/create','CREATE ANOTHER WRAP')}</div><p class="library-byline">${esc(latest?.profile.handle||person())} <em>Your editions, on record.</em></p>${latest?`<div class="library-feature"><img class="library-statue" src="/assets/art/core/oracle.png" alt=""><div class="library-edition">${stamp}<h2>YOUR 2026</h2><p class="mono-note">${reader.cards.length} CHAPTERS · ${esc(latest.period.label)}</p><div class="library-actions">${link('/watch/'+latest.id,icon('play')+'PLAY AGAIN',true)}${link('/watch/'+latest.id+'#summary','VIEW RECAP')}</div></div><a class="library-book" href="/ready/${latest.id}" data-route aria-label="Open your latest edition">${book(reader.model)}</a></div>`:`<div class="library-feature"><div class="library-empty"><p class="serif-line">${active(pending)?'Your next edition is on its way.':'Your book needs another look.'}</p>${link('/creating/'+pending.id,active(pending)?'VIEW PROGRESS':'PICK UP YOUR STORY',true)}</div><div class="library-book">${art(active(pending)?'queued-book':'recovery-book')}</div></div>`}<div class="library-bottom">${recent?`<div class="library-downloads"><a href="/export/${recent.id}" data-route>${icon('film-strip')}<strong>YOUR 2026 VIDEO</strong><span>${recent.status==='complete'?'DOWNLOAD':['failed','interrupted'].includes(recent.status)?'TRY AGAIN':'IN THE MAKING'} ${icon(recent.status==='complete'?'download-simple':'arrow-right')}</span></a></div>`:''}<div class="library-tools">${pending?link('/creating/'+pending.id,active(pending)?'VIEW PROGRESS':'RESUME STORY'):''}<button id="open-archive" class="journey-link">ALL EDITIONS & DOWNLOADS</button></div></div></section>`,'library');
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
 hideYearbook();
 screen.innerHTML='';$('journey-shell').hidden=true;$('watch-navigation').hidden=false;
 const index=reader.cards.findIndex(card=>card.id===location.hash.slice(1));
 document.body.classList.add('journey-watching');
 reader.show(index>=0?index:0);
 $('menu-motion').textContent=reader.options.motion?'Pause animations':'Play animations';
 if(play&&reader.index!==reader.cards.length-1)reader.play();
}
async function persistPreferences(){
 if(!reader.model||currentSample)return;
 const settings=reader.options,key=JSON.stringify(settings),id=currentId;
 if(key===lastPreferences)return;
 const save=saveChain.catch(()=>{}).then(()=>api('/api/me/wraps/'+encodeURIComponent(id)+'/preferences',settings));
 saveChain=save;
 await save;
 if(currentId===id)lastPreferences=key;
}
async function saveVideo(){
 const button=$('save-video'),version=routeVersion;
 if(button.disabled||!reader.model||reader.cards[reader.index]?.kind!=='summary')return;
 reader.pause();button.disabled=true;
 try{
  if(reader.cards.reduce((sum,card)=>sum+storyDuration(card.kind),0)>300000)throw Error('Choose fewer moments for a video under five minutes.');
  const snapshot=reader.snapshot;
  await persistPreferences();await saveChain;
  if(version!==routeVersion)return;
  const job=await api('/api/me/exports',snapshot);
  if(version===routeVersion)navigate('/export/'+job.id);
 }catch(error){if(version===routeVersion)reader.toast(error.message||'Video couldn’t start. Try again.')}
 finally{button.disabled=false}
}
let mediaUrl=null,mediaPoster=null,mediaJob=null;
function clearMedia(){if(mediaUrl)URL.revokeObjectURL(mediaUrl);if(mediaPoster)URL.revokeObjectURL(mediaPoster);mediaUrl=null;mediaPoster=null;mediaJob=null}
async function authorizedMedia(path){const response=await authFetch(path);if(!response.ok)throw Error('The download couldn’t load. Please retry.');return URL.createObjectURL(await response.blob())}
function exportCaption(options=reader.options){return `${options.handle?reader.model.profile.handle+' · ':''}My 2026, on record. #Trenchbook`}
function readyToShare({url,filename,poster='',options=reader.options}){
 present(`<section class="export-stage"><div class="export-heading">${stamp}<h1>READY<br>TO SHARE.</h1><p class="serif-line">Your year, ready for the timeline.</p></div><div class="export-layout"><div class="export-preview"><div class="bound-book"><div class="bound-page"><video id="finished-video" controls playsinline preload="metadata" src="${esc(url)}" ${poster?`poster="${esc(poster)}"`:''} aria-label="Your full wrap video"></video><button id="preview-play" class="preview-play" aria-label="Play exported video">${icon('play')}</button></div><img class="bound-frame" src="/assets/art/journey/book-frame.png" alt=""></div></div><div class="export-actions"><p class="export-saved serif-line">${icon('check')}Your video is saved in My Trenchbook.</p><p class="mono-note">${'1080 × 1920 · MP4 · '+(options.music?'WITH MUSIC':'WITHOUT MUSIC')+(options.amounts?' · INCLUDES DOLLAR AMOUNTS':'')}</p><a class="journey-button" href="${esc(url)}" download="${esc(filename)}">${icon('download-simple')}DOWNLOAD VIDEO</a><button id="export-copy" class="journey-link">${icon('copy')}COPY CAPTION</button><label class="caption-label sr-only" for="export-caption">A caption to go with it</label><textarea id="export-caption" readonly rows="2">${esc(exportCaption(options))}</textarea><div class="export-links">${link('/my','MY TRENCHBOOK')}${link('/watch/'+currentId+'#summary','VIEW RECAP')}</div></div></div></section>`,'export-ready');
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
  readyToShare({url:mediaUrl,filename:job.filename,poster:mediaPoster||'',options:job.options});return;
 }
 if(['failed','interrupted'].includes(job.status)){
  present(`<section class="journey-hero recovery-hero"><div class="hero-copy">${stamp}<h1>LET’S GIVE IT<br>ANOTHER TAKE.</h1><p class="serif-line">The video didn’t finish. You can save it again from your recap.</p><div class="hero-actions">${link('/watch/'+currentId+'#summary','BACK TO MY RECAP',true)}${link('/my','MY TRENCHBOOK')}</div></div><div class="hero-visual">${art('recovery-book')}</div></section>`,'recovery');return;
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
  if(publicPage(location.pathname)){
   const cover=location.pathname==='/';
   const job=me?.jobs.find(active);
   annual({cover,handle:id,job,bookId:job?null:me?.wraps[0]?.id});
   if(!cover&&!id&&me){
    const owner=me.user.id,bookIdBefore=me.wraps[0]?.id;
    try{
     const next=await api('/api/me');
     if(version!==routeVersion||owner!==me?.user.id)return;
     me=next;
     const current=next.jobs.find(active);
     const finished=job&&!current&&next.jobs.find(row=>row.id===job.id);
     if(finished){showJob(finished);return}
     if(current||job||next.wraps[0]?.id!==bookIdBefore)annual({cover,handle:id,job:current,bookId:current?null:next.wraps[0]?.id});
     if(current)schedule(()=>route(),3000);
    }catch{if(job)schedule(()=>route(),4000)}
   }
   return;
  }
  if(!me){location.reload();return}
  await refresh();if(version!==routeVersion)return;
  const entry=entryRoute(location.pathname);
  if(entry!==location.pathname){navigate(entry,{replace:true});return}
  if(page==='my'){await library(version);return}
  if(page==='create'){
   const running=me.jobs.find(active);
   if(running)navigate('/creating/'+running.id,{replace:true});else form();
   return;
  }
  if(page==='creating'){
   const job=await api('/api/me/jobs/'+encodeURIComponent(id));if(version!==routeVersion)return;showJob(job);
   if(active(job))schedule(()=>route(),1800);return;
  }
  if(page!=='export')clearMedia();
  if(page==='export'){
   if(id==='image'){
    const wrap=new URL(location.href).searchParams.get('wrap');
    navigate(wrap?'/watch/'+encodeURIComponent(wrap)+'#summary':'/my',{replace:true});
   }else await exportView(await api('/api/me/exports/'+encodeURIComponent(id)),version);
   return;
  }
  if(['sample','ready','watch','finale','share'].includes(page)&&id){
   const isSample=!id.startsWith('book-');if(isSample&&!['aryan','frankdegods'].includes(id))throw Error('Unknown sample');
   await loadEdition(id,isSample);if(version!==routeVersion)return;
   if(page==='watch'||page==='sample'){watch(play);return}
   if(page==='ready'){if(isSample)ready();else annual({bookId:id,ownTitle:editionTitle(reader.cards,reader.model.stats)});return}
   navigate('/watch/'+id+'#summary',{replace:true});return;
  }
  navigate('/my',{replace:true});
 }catch(error){if(version!==routeVersion)return;if(error.status===404){present(`<section class="route-error">${stamp}<h1>THIS EDITION<br>ISN’T HERE.</h1><p class="serif-line">It may belong to another account, or the link may be incomplete.</p>${link('/my','MY TRENCHBOOK',true)}</section>`)}else connectionError(location.pathname)}
}

// Route links stay ordinary links, so opening a new tab still works.
document.addEventListener('click',event=>{
 const anchor=event.target.closest('a[data-route]');
 if(!anchor||(!me&&!publicPage(anchor.pathname))||event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
 event.preventDefault();document.querySelectorAll('dialog[open]').forEach(dialog=>dialog.close());
 const path=anchor.getAttribute('href');navigate(path,{play:path.startsWith('/watch/')&&!path.includes('#summary')});
});
window.addEventListener('popstate',()=>void route());
$('watch-back').addEventListener('click',()=>{
 if(reader.cards[reader.index]?.kind==='summary')reader.go(reader.index-1);
 else navigate('/my');
});
$('save-video').addEventListener('click',saveVideo);
$('watch-receipt').addEventListener('click',()=>reader.receipt());
$('watch-more').addEventListener('click',()=>{reader.pause();$('story-menu').showModal()});
$('menu-moments').addEventListener('click',()=>{$('story-menu').close();reader.openMoments()});
$('menu-about').addEventListener('click',()=>{$('story-menu').close();reader.receipt(true)});
$('menu-motion').addEventListener('click',()=>{reader.setOptions({motion:!reader.options.motion});$('story-menu').close();watch()});
document.addEventListener('story-preferences',()=>{void persistPreferences().catch(()=>reader.toast('Your changes couldn’t save. Please retry.'))});
$('library-dialog').addEventListener('close',()=>$('open-archive')?.focus({preventScroll:true}));
$('journey-account').append($('account-controls'));
$('journey-date').textContent=new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',year:'numeric'}).format(new Date()).toUpperCase();
$('local-account').addEventListener('click',()=>reader.toast('Local preview · saved only in this project'));
if(publicPage(location.pathname))void route();
void startAuthentication({
 async onSignedIn(value={}){
  account=value;if(!publicPage(location.pathname))loading();
  try{
   await refresh();$('local-account').hidden=!me.user.localPreview;
   if(account.userId&&account.userId!==me.user.id)throw Error('Your signed-in account could not be verified. Please sign in again.');
   $('journey-account').dataset.local=String(me.user.localPreview);
   await route();
  }catch{connectionError('/my')}
 },
 onSignedOut(){++routeVersion;++loadVersion;clearTimeout(pollTimer);reader.clear();clearMedia();me=null;account={};currentId=null;lastPreferences=null;hideYearbook();$('journey-shell').hidden=true;$('watch-navigation').hidden=true;document.body.classList.remove('journey-watching');if(publicPage(location.pathname))void route()}
});
