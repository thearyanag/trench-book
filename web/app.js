import {authFetch} from './auth.js';
import {renderCard,surfaceFor,esc} from './cards.js';
import {createSceneMotion,storyDuration} from './motion.js';
import {historical,historyDescription} from './scrapbook-history.js';
import {recapSelection} from './recap.js';
import {createAdaptiveMusic} from './music.js';
import {copyRecap,recapCaption,xIntent} from './share-x.js';

const icons={
 sound:'m11 5-6 4H2v6h3l6 4zM15 8a6 6 0 0 1 0 8M18 5a10 10 0 0 1 0 14',silent:'m11 5-6 4H2v6h3l6 4zM16 9l6 6m0-6-6 6',
 video:'M4 3h16v18H4zM4 7h16M4 17h16M8 3v4m8-4v4M8 17v4m8-4v4m-6-12 5 3-5 3z',
 left:'M14 5 7 12l7 7',right:'m10 5 7 7-7 7',diagonal:'M6 18 18 6M6 6h12v12',
 download:'M12 3v11m-4-4 4 4 4-4M5 15v5h14v-5',copy:'M8 8h12v12H8zM16 8V4H4v12h4',
 receipt:'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6m-6 4h6',
 info:'M12 11v6m0-10h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
 play:'m9 5 10 7-10 7z',pause:'M9 5v14M15 5v14',close:'m6 6 12 12M18 6 6 18',
 expand:'M8 3H3v5m13-5h5v5M3 16v5h5m8 0h5v-5',collapse:'M3 8h5V3m13 5h-5V3M8 21v-5H3m13 5v-5h5',
 sliders:'M4 7h8m4 0h4M4 17h3m4 0h9M12 4v6M7 14v6',list:'M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01',
 check:'m5 12 4 4L19 6',story:'M6 3h12v18H6zM9 6h6',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 motion:'M3 8c3-6 6 6 9 0s6 6 9 0M3 16c3-6 6 6 9 0s6 6 9 0',still:'M4 4l16 16M3 9c3-6 6 6 9 0s6 6 9 0M3 17c3-6 6 6 9 0'
};
const icon=name=>`<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[name]||icons.info}"/></svg>`;
function mountIcons(root=document){root.querySelectorAll('[data-icon]').forEach(el=>{el.innerHTML=icon(el.dataset.icon)})}
const $=id=>document.getElementById(id);
const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)');
let stored={};try{stored=JSON.parse(localStorage.getItem('trenchbook-sharing')||localStorage.getItem('baglore-sharing')||'{}')}catch{}
const state={wrap:null,selected:new Set(),index:0,mode:'story',amounts:stored.amounts!==false,handle:stored.handle!==false,
 timezone:'Asia/Kolkata',playing:false,focus:false,animation:null,playingSince:0,motion:stored.motion!==false,music:stored.music!==false};
let profiles=[],draftSelection=new Set(),toastTimer,requestToken=0;
const sceneMotion=createSceneMotion($('card-frame'),{enabled:()=>state.motion&&!reducedMotion.matches&&state.mode==='story'});
const selectedCards=()=>recapSelection(state.wrap.cards.filter(c=>state.selected.has(c.id)));
const currentCard=()=>selectedCards()[state.index];
let trackRecap=()=>{}, trackAction=()=>{};
// Content blockers and telemetry failures must never block the reader.
import('./metrics.js').then(metrics=>{
 trackAction=metrics.trackAction;
 trackRecap=metrics.recapTracker(trackAction);
 metrics.trackPage();
 updateRecapView();
}).catch(()=>{});
function updateRecapView(){
 trackRecap(!!state.wrap?.id?.startsWith('book-')&&!$('workspace').hidden&&
  !$('recap-actions').hidden&&document.body.classList.contains('journey-watching'),!document.hidden);
}
document.addEventListener('visibilitychange',updateRecapView);
const desk=$('workspace');
const finePointer=matchMedia('(min-width:761px) and (hover:hover) and (pointer:fine)');
function deskLight(card){
 if(card.outcome==='loss'||['ran-after','drawdown'].includes(card.kind))return 'red';
 if(card.outcome==='gain'||['clean-exit','conviction'].includes(card.kind))return 'green';
 const value=Number(card.values?.reportedPnl??card.values?.realized_pnl_usd_gross??card.values?.peak);
 return value<0?'red':value>0?'green':'neutral';
}
function centerDesk(){
 desk.style.removeProperty('--desk-x');
 desk.style.removeProperty('--desk-y');
}
document.addEventListener('pointermove',event=>{
 if(desk.hidden||!finePointer.matches||!desk.classList.contains('desk-motion')||event.pointerType!=='mouse')return;
 desk.style.setProperty('--desk-x',((.5-event.clientX/innerWidth)*14).toFixed(1)+'px');
 desk.style.setProperty('--desk-y',((.5-event.clientY/innerHeight)*10).toFixed(1)+'px');
},{passive:true});
document.documentElement.addEventListener('pointerleave',centerDesk);
finePointer.addEventListener('change',centerDesk);
let musicState={status:'idle',arrangement:'light',playing:false},musicErrorShown=false;
const music=createAdaptiveMusic({onChange:value=>{
 musicState=value;musicControls();
 if(value.status==='error'&&!musicErrorShown){musicErrorShown=true;toast('Music couldn’t load. You can keep exploring.')}
 if(value.status==='playing')musicErrorShown=false;
}});
function musicControls(){
 const button=$('sound-toggle'),failed=musicState.status==='error',on=state.music&&!failed;
 const label=failed?'Retry music':on?'Turn music off':'Turn music on';
 button.setAttribute('aria-pressed',String(on));button.setAttribute('aria-label',label);button.title=label;
 button.setAttribute('aria-busy',String(musicState.status==='loading'));
 button.classList.toggle('is-off',!on);button.classList.toggle('is-playing',musicState.playing);
 button.dataset.arrangement=musicState.arrangement;button.dataset.musicStatus=musicState.status;
 $('sound-status').textContent=failed?'Music is unavailable. Tap sound to retry.':musicState.status==='loading'?'Loading music.':on?(musicState.playing?'Music on.':'Sound on when you play.'):'Music off.';
}

function toast(message){clearTimeout(toastTimer);$('toast').textContent=message;$('toast').classList.add('visible');toastTimer=setTimeout(()=>$('toast').classList.remove('visible'),2500)}
function savePreferences(){document.dispatchEvent(new CustomEvent('story-preferences',{detail:sharingOptions()}))}
function updateLocation(){if(!document.body.classList.contains('journey-watching'))return;const url=new URL(location.href);url.hash=currentCard().id;history.replaceState(null,'',url)}
function renderProgress(){const cards=selectedCards();$('progress').innerHTML=cards.map((c,i)=>`<span class="progress-segment ${i<state.index?'past':i===state.index?'current':''}"><span></span></span>`).join('');$('progress').style.setProperty('--played',state.playing?'0':'1')}

function playbackControls(){
 $('play-label').textContent=state.playing?'Pause story':state.wrap&&state.index===selectedCards().length-1?'Replay story':'Play story';
 $('play').setAttribute('aria-label',$('play-label').textContent);$('play').classList.toggle('is-playing',state.playing);
}
function render(animate=false,direction=1){
 if(!state.wrap)return;
 const cards=selectedCards();state.index=Math.min(Math.max(0,state.index),cards.length-1);const card=cards[state.index];
 $('workspace').hidden=state.mode!=='story';$('overview').hidden=state.mode!=='overview';
 $('story-view').classList.toggle('active',state.mode==='story');$('overview-view').classList.toggle('active',state.mode==='overview');
 $('story-view').setAttribute('aria-pressed',String(state.mode==='story'));$('overview-view').setAttribute('aria-pressed',String(state.mode==='overview'));
 $('period-label').textContent=state.wrap.period.label;$('overview-period').textContent=state.wrap.period.label;
 const editions=state.wrap.specialEditionsUnlocked?.length||0;
 for(const id of ['edition-count','overview-edition-count']){
  $(id).hidden=!editions;
  $(id).textContent=`${editions} Special Edition${editions===1?'':'s'} unlocked`;
 }
 $('profile-avatar').replaceChildren();
 if(state.wrap.profile.avatarUrl){const avatar=document.createElement('img');avatar.src=state.wrap.profile.avatarUrl;avatar.alt='';avatar.width=32;avatar.height=32;avatar.style.cssText='width:100%;height:100%;object-fit:cover;border-radius:50%';$('profile-avatar').append(avatar)}else $('profile-avatar').textContent=state.wrap.profile.initials||state.wrap.profile.name[0];
 $('chapter-counter').textContent=`Card ${String(state.index+1).padStart(2,'0')} of ${cards.length}`;
 $('chapter-list').innerHTML=cards.map((c,i)=>`<button class="chapter ${i===state.index?'active':''}" data-chapter="${i}" ${i===state.index?'aria-current="step"':''}><span class="chapter-num">${String(i+1).padStart(2,'0')}</span><span class="chapter-label">${esc(c.title)}</span><span class="chapter-dot"></span></button>`).join('');
 const markup=renderCard(card,state.wrap,state,{index:state.index,total:cards.length,chapters:cards});
 sceneMotion.mount(markup,{animate:animate&&state.mode==='story',direction});
 $('card-announcement').textContent=`${state.index+1} of ${cards.length}. ${card.title}.`;
 const finale=card.kind==='summary';
 $('watch-back').setAttribute('aria-label',finale?'Previous card':'Back to class');
 $('workspace').classList.toggle('at-recap',finale);
 $('recap-actions').hidden=!finale;
 updateRecapView();
 $('watch-receipt').hidden=finale;
 $('previous').disabled=state.index===0;
 $('next').disabled=finale;
 if(finale&&document.body.classList.contains('journey-watching'))void prepareRecap(markup);
 else resetRecap();
 playbackControls();
 music.setCard(card);musicControls();
 const moving=state.motion&&!reducedMotion.matches;$('motion-toggle').classList.toggle('is-off',!moving);$('motion-toggle').disabled=reducedMotion.matches;
 desk.dataset.light=deskLight(card);
 desk.classList.toggle('desk-motion',moving);
 if(!moving)centerDesk();
 $('motion-toggle').setAttribute('aria-pressed',String(moving));$('motion-toggle').setAttribute('aria-label',moving?'Pause animations':'Play animations');
 $('motion-toggle').title=reducedMotion.matches?'Reduced motion is enabled on your device':moving?'Pause animations':'Play animations';
 $('focus-toggle').setAttribute('aria-pressed',String(state.focus));$('focus-toggle').setAttribute('aria-label',state.focus?'Exit focus mode':'Enter focus mode');$('focus-toggle').innerHTML=icon(state.focus?'collapse':'expand');
 document.body.classList.toggle('focus-mode',state.focus);
 renderProgress();mountIcons();updateLocation();
 if(state.mode==='overview')$('overview-grid').innerHTML=cards.map((c,i)=>`<button class="overview-card" data-open-card="${i}" aria-label="Open ${esc(c.title)}"><div class="mini-frame">${renderCard(c,state.wrap,state,{index:i,total:cards.length})}</div><p><span>${String(i+1).padStart(2,'0')}</span>${esc(c.title)}</p></button>`).join('');
}

// Mounting the reader also happens for previews and the library. Only signal
// progress from actual playback or navigation through a visible story.
function storyProgress(){
 if(state.mode==='story'&&!document.hidden&&document.body.classList.contains('journey-watching')){
  document.dispatchEvent(new CustomEvent('story-progress',{detail:{index:state.index}}));
 }
}
function go(index){
 if(index>=selectedCards().length){pause();return}
 const next=Math.max(index,0);
 if(next===state.index)return;
 const direction=next>state.index?1:-1;
 state.index=next;state.playingSince=performance.now();render(true,direction);
 if(direction>0)storyProgress();
}
function changeMode(mode){pause();state.mode=mode;if(mode==='overview')state.focus=false;render()}
function play(){
 const replay=state.index===selectedCards().length-1;
 state.playing=true;state.playingSince=performance.now();
 if(replay){state.index=0;render(true)}else{playbackControls();renderProgress();sceneMotion.resume()}
 storyProgress();
 if(state.music)void music.play(currentCard());
 const tick=now=>{
  if(!state.playing)return;const fraction=Math.min(1,(now-state.playingSince)/storyDuration(currentCard().kind));$('progress').style.setProperty('--played',String(fraction));
  if(fraction===1){if(state.index>=selectedCards().length-1){pause();return}go(state.index+1)}
  state.animation=requestAnimationFrame(tick);
 };state.animation=requestAnimationFrame(tick);
}
function pause({freeze=false}={}){state.playing=false;cancelAnimationFrame(state.animation);music.pause();sceneMotion.pause({settle:!freeze});if(state.wrap){playbackControls();$('progress').style.setProperty('--played','1')}}

async function loadWrap(id){
 music.pause();
 const token=++requestToken;state.playing=false;cancelAnimationFrame(state.animation);sceneMotion.clear();$('card-frame').replaceChildren();$('loading').hidden=false;$('workspace').hidden=true;$('overview').hidden=true;$('error').hidden=true;
 try{
  const response=await authFetch('/api/wraps/'+encodeURIComponent(id));if(!response.ok)throw Error('Wrap unavailable');const data=await response.json();if(token!==requestToken)return;
  await Promise.all([document.fonts.load('800 80px "Trenchbook Display"'),document.fonts.load('500 24px "Trenchbook Mono"'),document.fonts.load('italic 400 33px "Trenchbook Serif"')]);
  await document.fonts.ready;
  state.wrap=data;state.selected=new Set(data.defaultSelection);state.index=0;state.timezone=data.period.timezone||'UTC';
  const hash=location.hash.slice(1);const index=selectedCards().findIndex(c=>c.id===hash);if(index>=0)state.index=index;
  $('profile-select').value=id;$('loading').hidden=true;render(true);
 }catch{
  if(token!==requestToken)return;$('loading').hidden=true;$('error').hidden=false;
 }
}
async function boot(){
 try{const response=await authFetch('/api/wraps');if(!response.ok)throw Error();profiles=await response.json();$('profile-select').innerHTML=profiles.map(p=>`<option value="${esc(p.id)}">${esc(p.profile.name)}</option>`).join('');const wanted=new URL(location.href).searchParams.get('wrap');await loadWrap(profiles.some(p=>p.id===wanted)?wanted:profiles[0].id)}catch{$('loading').hidden=true;$('error').hidden=false}
}

function openMoments(){
 pause();draftSelection=new Set(state.selected);
 $('moments-grid').innerHTML=state.wrap.cards.map(c=>`<label class="moment-option"><input type="checkbox" value="${esc(c.id)}" ${draftSelection.has(c.id)?'checked':''} ${['cover','summary'].includes(c.kind)?'disabled':''}><span><strong>${esc(c.title)}</strong><small><span class="theme-dot" style="background:${surfaceFor(c).bg}"></span>${['cover','summary'].includes(c.kind)?'Always included':c.specialEdition?'SPECIAL EDITION':'Available moment'}</small></span></label>`).join('');
 updateSelectionCount();$('moments-dialog').showModal();
}
function updateSelectionCount(){$('selected-count').textContent=draftSelection.size>36?'Choose up to 36 chapters.':`${Math.max(0,draftSelection.size-2)} moments + cover & recap`;$('apply-moments').disabled=draftSelection.size>36}
function receipt(about=false){
 pause();const card=currentCard(),wrap=state.wrap,financial=['breakthrough','small-position'].includes(card.kind),chart=!!card.chart;
 const editorialNote=about&&wrap.editorial?.status==='curated'?'<h3>How the chapters were chosen</h3><p>Perplexity Decider helped select these chapters from verified moments. Figures and source receipts come from the original records. Headlines use a reviewed copy library.</p>':'';
 $('receipt-title').textContent=about?'About this wrap.':card.title;
 if(!about&&historical(card.kind)){
  const v=card.values;
  let html=`<p>${esc(historyDescription(card))}</p><h3>Where it came from</h3><p>${esc(card.sourceNote)}</p>`;
  if(card.token)html+=`<p>Solana mint · ${esc(card.token.asset.slice(7))}</p>`;
  for(const window of [v.before,v.after].filter(Boolean)){
   html+=`<p>${esc(window.from)} to ${esc(window.toExclusive)} (end excluded) · ${esc(window.wallets)} wallets, ${esc(window.trades)} trades</p>`;
  }
  for(const row of card.receipts)html+=`<a href="${esc(row.url)}" target="_blank" rel="noopener noreferrer">${esc(row.label)}${icon('diagonal')}</a>`;
  $('receipt-content').innerHTML=html;$('receipt-dialog').showModal();return;
 }
 if(wrap.sourceType==='fomo'||(card.platform==='Fomo'&&card.kind.startsWith('fomo-'))||card.values?.sourceKind==='fomo'){
  let html=`<p>${esc(about?wrap.coverage.note:card.description)}</p><div class="receipt-data"><div><span>Profile</span><strong>${esc(wrap.profile.handle)}</strong></div><div><span>Period</span><strong>${esc(wrap.period.label)}</strong></div><div><span>Source</span><strong>Fomo public API</strong></div><div><span>Network scope</span><strong>${esc(card.network||wrap.coverage.networkLabel)}</strong></div></div>`;
  html+=`<h3>What this card covers</h3><p>${esc(card.sourceNote)}</p><h3>Coverage</h3><p>${esc(wrap.coverage.note)}</p>`+editorialNote;
  if(card.token?.publicUrl)html+=`<a href="${esc(card.token.publicUrl)}" target="_blank" rel="noopener noreferrer">${esc(card.token.label)} on Fomo${icon('diagonal')}</a>`;
  for(const p of card.receipts||[])html+=`<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer"><span>${esc(p.label)}${p.at?`<span class="receipt-date">${esc(new Date(p.at).toLocaleDateString())}</span>`:''}</span>${icon('diagonal')}</a>`;
  html+='<p class="receipt-footnote">Collected public API responses feed this card through the Trenchbook backend. Authentication credentials are not part of the card payload.</p>';
  $('receipt-content').innerHTML=html;$('receipt-dialog').showModal();return;
 }
 const activity=card.kind==='thesis'?'1 Fomo closed position':card.kind==='reciprocal'?`${card.values.followingReturned} following / ${card.values.followersReturned} followers read`:card.kind==='best-call'?`${card.values.calls} public Pump calls`:`${wrap.stats.swaps} indexed ${wrap.stats.swapLabel||'swaps'}`;
 let html=`<p>${esc(about?wrap.coverage.note:card.description)}</p><div class="receipt-data"><div><span>Profile</span><strong>${esc(wrap.profile.handle)}</strong></div><div><span>Covered period</span><strong>${esc(wrap.period.label)}</strong></div><div><span>Activity</span><strong>${esc(activity)}</strong></div><div><span>${card.kind==='reciprocal'?'Source':'Network'}</span><strong>${card.kind==='reciprocal'?'Fomo public profiles':'Solana spot'}</strong></div></div>`+editorialNote;
 if(card.token?.asset?.startsWith('solana:')&&!about){const mint=card.token.asset.slice(7);html+=`<h3>Token</h3><a href="${esc('https://solscan.io/token/'+mint)}" target="_blank" rel="noopener noreferrer"><span>${esc(card.token.label)}<span class="receipt-date">${esc(mint)}</span></span>${icon('diagonal')}</a>`}
 if(financial)html+=`<h3>What this gain covers</h3><p>Based on positions with supported entry costs. ${wrap.stats.supportedDisposals} disposals have supported basis; ${wrap.stats.excludedDisposals} others are excluded. This is not the wallet’s complete profit and loss.</p><p>${esc(wrap.coverage.financialNote)}</p>`;
 if(chart)html+=`<h3>How to read the price comparison</h3><p>${esc(wrap.coverage.priceNote)} This chapter uses ${card.chart.candles} full candles inside the comparison window. A later market price does not establish that the entire position could have been sold at that price.</p>`;
 if(card.kind==='drawdown')html+='<p>The percentage uses the lowest price after the exit. The chart’s final label shows a later closing price, which can differ from that low.</p>';
 if(card.kind==='top-five')html+='<h3>Why these five?</h3><p>Tokens are ranked by distinct active days, then indexed swap transactions. This is an activity portrait, not a profit leaderboard.</p>';
 if(card.kind==='conviction')html+='<h3>A supported holding chapter</h3><p>The holding period is measured within the covered account history. Still open refers to the dated snapshot, not a live balance.</p>';
 if(card.sourceNote&&!about)html+=`<h3>What this card covers</h3><p>${esc(card.sourceNote)}</p>`;
 if(wrap.profile.links)html+=`<h3>Public profiles</h3>${wrap.profile.links.map(p=>`<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">${esc(p.name)}${icon('diagonal')}</a>`).join('')}`;
 if(card.receipts?.length&&!about){html+=`<h3>${card.platform?'Source receipts':'Transaction receipts'}</h3>`;html+=card.receipts.map((p,i)=>`<a href="${esc(p.url||wrap.profile.publicUrl)}" target="_blank" rel="noopener noreferrer"><span>${esc(p.label||'View transaction '+(i+1))}${p.at?`<span class="receipt-date">${esc(new Date(p.at).toLocaleString('en-US',{dateStyle:'medium',timeStyle:'short'}))}</span>`:''}</span>${icon('diagonal')}</a>`).join('')}
 const wallet=card.sourceWallet||wrap.profile.wallet;
 if(wallet&&card.kind!=='reciprocal'){html+=`<h3>${card.platform==='Fomo'?'Fomo trading wallet':'Public source wallet'}</h3><a href="${esc('https://solscan.io/account/'+wallet)}" target="_blank" rel="noopener noreferrer"><span>${esc(wallet.slice(0,4)+'…'+wallet.slice(-4))}<span class="receipt-date">Open on Solscan</span></span>${icon('diagonal')}</a>`}
 html+=`<p class="receipt-footnote">${esc(wrap.coverage.source)}. This preview uses real public data snapshots. Unavailable or unsupported moments stay out of the story.</p>`;
 $('receipt-content').innerHTML=html;$('receipt-dialog').showModal();
}

let fontData;
function blobDataUrl(blob){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(blob)})}
const imageData=new Map();
async function embedCardImages(svg){
 await Promise.all([...svg.querySelectorAll('image')].map(async image=>{
  const href=image.getAttribute('href');
  try{
   if(!['/assets/tokens/','/assets/profiles/','/assets/art/'].some(prefix=>href?.startsWith(prefix)))throw Error('Unsupported artwork');
   if(!imageData.has(href))imageData.set(href,(async()=>{const response=await fetch(href);if(!response.ok)throw Error('Image unavailable');return blobDataUrl(await response.blob())})());
   image.setAttribute('href',await imageData.get(href));
  }catch{imageData.delete(href);(image.closest('[data-logo-image]')||image).remove()}
 }));
}
async function exportFontData(){
 if(!fontData)fontData=Promise.all(['BarlowCondensed-ExtraBold.ttf','DM-Sans.ttf','IBMPlexMono-Medium.ttf','InstrumentSerif-Italic.ttf'].map(async name=>{const response=await fetch('/assets/fonts/'+name);if(!response.ok)throw Error('Font unavailable');return blobDataUrl(await response.blob())}));
 return fontData;
}
async function createRecapFile(markup,name){
  const filename=`trenchbook-${name.replace(/^@/,'').replace(/[^a-z0-9_-]/gi,'-')}-2026.png`;
  const svg=new DOMParser().parseFromString(markup,'image/svg+xml').documentElement;
  const [fonts]=await Promise.all([exportFontData(),embedCardImages(svg)]);
  const width=1080,height=1920;
  svg.setAttribute('width',width);svg.setAttribute('height',height);
  const style=document.createElementNS('http://www.w3.org/2000/svg','style');style.textContent=`@font-face{font-family:'Trenchbook Display';src:url('${fonts[0]}') format('truetype');font-weight:800}@font-face{font-family:'Trenchbook Sans';src:url('${fonts[1]}') format('truetype');font-weight:100 900}@font-face{font-family:'Trenchbook Mono';src:url('${fonts[2]}') format('truetype');font-weight:500}@font-face{font-family:'Trenchbook Serif';src:url('${fonts[3]}') format('truetype');font-style:italic;font-weight:400}`;svg.prepend(style);
  const source=new Blob([new XMLSerializer().serializeToString(svg)],{type:'image/svg+xml;charset=utf-8'});const sourceUrl=URL.createObjectURL(source);const img=new Image();
  try{img.src=sourceUrl;await img.decode();const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;canvas.getContext('2d').drawImage(img,0,0,width,height);const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));if(!blob)throw Error('Export failed');return new File([blob],filename,{type:'image/png'})}finally{URL.revokeObjectURL(sourceUrl)}
}

// Keep the PNG ready so the clipboard write starts within the tap gesture.
let recapFile=null,recapVersion=0;
const shareButton=$('share-year');
function resetRecap(){
 ++recapVersion;recapFile=null;shareButton.disabled=true;
}
async function prepareRecap(markup){
 resetRecap();
 const version=recapVersion;
 try{
  const file=await createRecapFile(markup,state.handle&&state.wrap.profile.handle||'trader');
  if(version===recapVersion)recapFile=file;
 }catch{
  fontData=null;
  if(version===recapVersion)toast('The recap couldn’t load. Tap Share to retry.');
 }finally{if(version===recapVersion)shareButton.disabled=false}
}
function download(file){
 const link=document.createElement('a');link.href=URL.createObjectURL(file);link.download=file.name;
 document.body.append(link);link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}
shareButton.addEventListener('click',async()=>{
 if(shareButton.disabled||!state.wrap||currentCard().kind!=='summary')return;
 if(state.wrap.id.startsWith('book-'))trackAction('share_click');
 pause();
 const file=recapFile;
 if(!file){
  const cards=selectedCards();
  await prepareRecap(renderCard(cards.at(-1),state.wrap,state,{chapters:cards,index:cards.length-1,total:cards.length}));
  if(recapFile)toast('Your recap is ready. Tap Share.');
  return;
 }
 const version=recapVersion;
 const intent=xIntent(recapCaption(selectedCards(),state.wrap.stats));
 shareButton.disabled=true;
 try{
  const copied=await copyRecap(file);
  if(version!==recapVersion)return;
  if(copied){
   const paste=matchMedia('(pointer: coarse)').matches?'Tap and hold to paste':'Paste with '+(/Mac/.test(navigator.platform)?'⌘V':'Ctrl+V');
   toast('Card copied! '+paste+' in X.');
  }else{
   download(file);
   toast('Copy unavailable. Attach the downloaded PNG in X.');
  }
  // Same-tab navigation avoids popup blockers. Back returns to this recap.
  await new Promise(resolve=>setTimeout(resolve,copied?1500:2200));
  if(version===recapVersion&&!document.hidden)location.assign(intent);
 }catch{
  if(version===recapVersion)toast('Couldn’t open X. Tap Share to retry.');
 }finally{
  if(version===recapVersion)shareButton.disabled=false;
 }
});
$('replay').addEventListener('click',()=>{pause();play()});
mountIcons();
document.addEventListener('error',e=>{if(e.target?.localName==='image')e.target.closest('[data-logo-image]')?.remove()},true);
$('story-view').addEventListener('click',()=>changeMode('story'));$('overview-view').addEventListener('click',()=>changeMode('overview'));
$('profile-select').addEventListener('change',e=>loadWrap(e.target.value));$('retry').addEventListener('click',boot);
$('previous').addEventListener('click',()=>go(state.index-1));$('next').addEventListener('click',()=>go(state.index+1));
$('play').addEventListener('click',()=>state.playing?pause({freeze:true}):play());$('focus-toggle').addEventListener('click',()=>{state.focus=!state.focus;render()});
$('motion-toggle').addEventListener('click',()=>{state.motion=!state.motion;savePreferences();if(state.playing)state.playingSince=performance.now();render(state.motion)});
$('sound-toggle').addEventListener('click',()=>{
 if(!state.wrap)return;
 state.music=musicState.status==='error'?true:!state.music;savePreferences();
 if(state.music)void music.play(currentCard());else music.pause();
 musicControls();
});
reducedMotion.addEventListener('change',()=>{if(state.wrap&&!$('workspace').hidden)render()});
$('chapter-list').addEventListener('click',e=>{const button=e.target.closest('[data-chapter]');if(button)go(Number(button.dataset.chapter))});
$('overview-grid').addEventListener('click',e=>{const button=e.target.closest('[data-open-card]');if(button){state.index=Number(button.dataset.openCard);state.mode='story';render(true)}});
for(const id of ['choose-moments','overview-choose','mobile-chapters'])$(id).addEventListener('click',openMoments);
$('moments-grid').addEventListener('change',e=>{if(e.target.type!=='checkbox')return;e.target.checked?draftSelection.add(e.target.value):draftSelection.delete(e.target.value);updateSelectionCount()});
$('apply-moments').addEventListener('click',()=>{const before=currentCard().id;state.selected=new Set(draftSelection);const index=selectedCards().findIndex(c=>c.id===before);state.index=index>=0?index:Math.min(state.index,selectedCards().length-1);$('moments-dialog').close();render(true);savePreferences()});
document.querySelectorAll('.close-dialog').forEach(b=>b.addEventListener('click',()=>b.closest('dialog').close()));
document.querySelectorAll('dialog').forEach(d=>d.addEventListener('click',e=>{if(e.target===d){const r=d.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)d.close()}}));
$('about-wrap').addEventListener('click',()=>receipt(true));
let pointerStart;
$('card-frame').addEventListener('pointerdown',e=>{pointerStart={x:e.clientX,y:e.clientY}});
$('card-frame').addEventListener('pointerup',e=>{if(!pointerStart)return;const x=e.clientX-pointerStart.x,y=e.clientY-pointerStart.y;pointerStart=null;if(Math.abs(x)>45&&Math.abs(x)>Math.abs(y)*1.5)go(state.index+(x<0?1:-1))});
$('card-frame').addEventListener('pointercancel',()=>{pointerStart=null});
document.addEventListener('keydown',e=>{if(!state.wrap||$('workspace').hidden||document.querySelector('dialog[open]')||e.target.closest('input,select,textarea'))return;if(e.key==='ArrowRight'){e.preventDefault();go(state.index+1)}else if(e.key==='ArrowLeft'){e.preventDefault();go(state.index-1)}else if(e.key===' '&&(e.target===$('card-frame')||e.target===document.body)){e.preventDefault();state.playing?pause({freeze:true}):play()}else if(e.key==='Escape'&&state.focus){state.focus=false;render()}});
let resumeMotionOnVisible=false;
document.addEventListener('visibilitychange',()=>{if(document.hidden){resumeMotionOnVisible=!sceneMotion.isPaused();pause()}else if(resumeMotionOnVisible){sceneMotion.resume();resumeMotionOnVisible=false}});
window.addEventListener('pagehide',event=>{pause();sceneMotion.clear();if(!event.persisted)music.dispose()});
function clear(){
 trackRecap(false);
 ++requestToken;pause();state.wrap=null;state.selected=new Set();
 document.querySelectorAll('dialog[open]').forEach(dialog=>dialog.close());
 resetRecap();
 for(const id of ['workspace','overview','loading','error'])$(id).hidden=true;
 $('card-frame').replaceChildren();$('overview-grid').replaceChildren();
}
function sharingOptions(){return{cards:selectedCards().map(c=>c.id),amounts:state.amounts,handle:state.handle,music:state.music,motion:state.motion,timezone:state.timezone}}
async function mount(model,preferences={}){
 pause();state.wrap=model;state.selected=new Set(preferences.cards||model.defaultSelection);state.index=0;state.mode='story';state.focus=true;
 for(const key of ['amounts','handle','music','motion'])state[key]=preferences[key]!==false;
 state.timezone=preferences.timezone||model.period.timezone||'UTC';
 await Promise.all([document.fonts.load('800 80px "Trenchbook Display"'),document.fonts.load('500 24px "Trenchbook Mono"'),document.fonts.load('italic 400 33px "Trenchbook Serif"'),document.fonts.load('500 24px "Trenchbook Sans"')]);
 const index=selectedCards().findIndex(c=>c.id===location.hash.slice(1));if(index>=0)state.index=index;
 render();hide();
}
function hide(){trackRecap(false);resetRecap();pause();for(const id of ['workspace','overview','loading','error'])$(id).hidden=true;document.body.classList.remove('focus-mode')}
function show(index=state.index){state.mode='story';state.focus=true;state.index=index;render(true)}
export const reader={mount,show,hide,clear,play,pause,go,openMoments,receipt,toast,
 videoDownloaded:()=>trackAction('video_download'),
 get model(){return state.wrap},get cards(){return state.wrap?selectedCards():[]},get index(){return state.index},
 get options(){return sharingOptions()},get snapshot(){return{wrap:state.wrap.id,snapshotId:state.wrap.snapshotId,...sharingOptions(),amounts:false}},
 setOptions(values){Object.assign(state,values);if(values.cards)state.selected=new Set(values.cards);render();hide();savePreferences()}
};
