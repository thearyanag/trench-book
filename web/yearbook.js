import {esc} from './cards.js';
import {sourceForm,wireSources} from './sources.js';
import {yearbookPhoto} from './yearbook-photo.js';

const root=document.getElementById('annual');
const mobile=matchMedia('(max-aspect-ratio:1/1)');
const pad=n=>String(n).padStart(2,'0');
const route=(href,label,cls='')=>`<a class="${cls}" href="${esc(href)}" data-route>${label}</a>`;
const motto={
 'The Believer':'Good things take time.',
 'The Caller':'They put it on record.',
 'The Regular':'Back for another round.',
 'On Record':'A year in the trenches.'
};
const silhouette='<img class="yb-figure" src="/assets/art/core/oracle.png" alt="">';
let people=null,loading=null,failed=false,loadedAt=0,view=null;
const handleOf=account=>account?.handle?.replace(/^@/,'')||'';
const entryURL=row=>'/class/'+encodeURIComponent(row.handle);
const stage=job=>job.status==='queued'?(job.ahead?job.ahead+' ahead':'In line'):
 ({resolving:'Finding profiles…',enriching:'Finding moments…',assembling:'Binding pages…',editing:'Choosing chapters…',complete:'Finishing up…'})[job.phase]||'Reading trades…';

function photo(person){
 const portrait=yearbookPhoto(person?.avatarUrl);
 const fallback=portrait?.fallback?` data-fallback="${esc(portrait.fallback)}"`:'';
 const image=portrait?`<img src="${esc(portrait.src)}"${fallback} alt="" referrerpolicy="no-referrer">`:'';
 return `<div class="yb-photo">${silhouette}${image}</div>`;
}
root.addEventListener('error',({target})=>{
 if(!target.matches?.('.yb-photo img:not(.yb-figure)'))return;
 const fallback=target.dataset.fallback;
 if(!fallback){target.remove();return}
 delete target.dataset.fallback;
 target.src=fallback;
},true);

function profile(row){
 const href=entryURL(row);
 return route(href,`${photo(row)}<strong>@${esc(row.handle)}</strong><em>${esc(row.title)}</em>`,'yb-tile');
}

function firstSlot(){
 const {account,job,bookId,forming,ownTitle}=view;
 const handle=handleOf(account);
 if(!forming&&!bookId&&!job){
  return route('/create',`<div class="yb-invite"><span>+<i>↗</i></span><b>BE PART OF<br>THE<br>TRENCHES</b></div>
    <strong>CREATE MY CARD ↗</strong>`,'yb-tile yb-join');
 }
 const match=people?.find(p=>p.handle.toLowerCase()===handle.toLowerCase());
 const label=job?stage(job):bookId?'▶ PLAY MY YEAR':'YOUR SPOT';
 const caption=job?'Check back in a minute.':bookId?ownTitle||match?.title||'Class of ’26':'Class of ’26';
 const inner=`${photo(match?.avatarUrl?match:account)}<span class="yb-band${job?' working':''}" role="status">${esc(label)}</span>
  <strong>${handle?'@'+esc(handle):'Your entry'}</strong><em>${esc(caption)}</em>`;
 return bookId?route('/watch/'+bookId,inner,'yb-tile yb-own ready'):`<div class="yb-tile yb-own">${inner}</div>`;
}

function spread(left,right,extra=''){
 return `<div class="yb-spread ${extra}">${left}${right}</div>`;
}
function page(side,heading,content,foot){
 return `<section class="yb-leaf ${side}"><header>${heading}</header><div class="yb-page">${content}</div><footer>${foot}</footer></section>`;
}

function filler(count){
 if(count>=4)return '';
 const message=failed?'<button data-retry>Retry loading the class ↻</button>':
  !people?'Opening the class…':people.length?'Still early.':'Be the first in the book.';
 return `<div class="yb-space room-${4-count}">
  <img src="/assets/art/core/winged-nike.png" alt=""><em>${message}</em></div>`;
}

function grid(rows){
 return `<div class="yb-grid">${rows.join('')}${filler(rows.length)}</div>`;
}

function turn(dir,label){
 return `<button type="button" data-turn="${dir}">${label}</button>`;
}
function entry(row){
 const number=String(row.number).padStart(4,'0');
 return spread(
  page('left',route('/class','← BACK TO CLASS')+'<b>TRENCHBOOK</b>',
   `<div class="yb-portrait">${photo(row)}<strong>@${esc(row.handle)}</strong></div>`,
   `<span>ENTRY № ${number}</span>${route('/create','CREATE MY CARD ↗')}`),
  page('right','<b>CLASS OF 2026</b><span>VOL. 01</span>',
   `<div class="yb-feature"><h1>${esc(row.title.toUpperCase()).replace(' ','<br>')}.</h1>
    <p>${esc(motto[row.title]||motto['On Record'])}</p>${silhouette}
    <span class="yb-patch">CLASS OF ’26</span></div>`,
   (row.number>1?route(entryURL(people[row.number-2]),'← PREV'):'<span></span>')+
   (row.number<people.length?route(entryURL(people[row.number]),'NEXT →'):route('/class','CLASS ↗'))),
  'yb-featured');
}

function directory(){
 const {account,job,bookId,forming}=view;
 const self=handleOf(account).toLowerCase();
 const roster=(people||[]).filter(row=>!(job||bookId||forming)||row.handle.toLowerCase()!==self);
 const rows=[firstSlot(),...roster.map(profile)];
 const per=mobile.matches?4:8;
 const pages=Math.ceil(rows.length/per);
 view.page=Math.min(pages-1,Math.max(0,view.page));
 const offset=view.page*per;
 const controls='<button data-search aria-label="Find a trader">⌕ FIND A TRADER</button>';
 const left=page('left',route('/','TRENCHBOOK ’26','yb-name')+(mobile.matches&&!forming?controls:'<span>VOL. 01</span>'),
  grid(rows.slice(offset,offset+4)),
  (offset?turn(-1,'← PREV'):route('/','← COVER'))+
  (mobile.matches&&pages>view.page+1?turn(1,'NEXT →'):'<span>CLASS OF 2026</span>'));
 if(forming){
  const panel=page('right','<b>CLASS OF 2026</b><span>YOUR ENTRY</span>',
   `<div class="yb-form"><span class="yb-patch">${self?'@'+esc(handleOf(account)):'EDITION ’26'}</span>
    <h1>WHERE DID<br>YOU TRADE?</h1>${sourceForm()}
    <p class="yb-notice">Your X handle, photo and edition title join the public yearbook. Trades stay private.</p></div>`,
   route('/class','← BACK TO CLASS')+'<span>02</span>');
  return spread(left,panel,'yb-forming');
 }
 const right=page('right','<b>CLASS OF 2026</b>'+controls,grid(rows.slice(offset+4,offset+8)),
  `<span>${pad(view.page+1)} / ${pad(pages)}</span>${view.page+1<pages?turn(1,'NEXT →'):route('/','CLOSE BOOK ↗')}`);
 return spread(left,right);
}

function utilities(){
 const {account,job,bookId,forming}=view;
 const home=route('/class','THE CLASS');
 const own=account?route('/my','MY TRENCHBOOK'):route('/create','SIGN IN WITH X');
 const create=bookId&&!forming?route('/create','+ NEW WRAP'):'';
 const elsewhere=view.page>0||view.handle;
 const status=job&&elsewhere?route('/creating/'+job.id,'VIEW PROGRESS'):
  bookId&&elsewhere?route('/watch/'+bookId,'▶ PLAY MY YEAR'):'';
 return `<nav class="yb-tools">${home}${status||create}${own}</nav>`;
}

function redraw(){
 if(!view||root.hidden)return;
 if(view.cover){
  root.innerHTML=`<a href="/class" data-route class="yb-cover" aria-label="Open Trenchbook, Class of 2026">
   <img src="/assets/art/journey/class-of-26.webp" alt="Trenchbook, the onchain yearbook. Class of 2026.">
   <span>OPEN BOOK →</span></a>`;
  return;
 }
 const person=people?.find(row=>row.handle.toLowerCase()===view.handle?.toLowerCase());
 const missing=`<div class="yb-message"><h1>${failed?'The class couldn’t load.':people?'Entry unavailable.':'Opening the book…'}</h1>${route('/class','← BACK TO CLASS')}</div>`;
 root.innerHTML=(view.handle?(person?entry(person):missing):directory())+utilities();
 if(view.forming)wireSources(root.querySelector('form'),view.formOptions);
}

async function loadClass(){
 if(!loading)loading=(async()=>{
  try{
   const response=await fetch('/api/yearbook',{signal:AbortSignal.timeout(20000)});
   if(!response.ok)throw Error();
   const data=await response.json();
   if(!Array.isArray(data.members))throw Error();
   people=data.members;loadedAt=Date.now();failed=false;
  }catch{failed=true}
  finally{loading=null}
 })();
 await loading;
 if(!view||view.cover)return;
 if(view.forming){
  // Loading portraits must not disturb typed input or restart profile lookups.
  const left=root.querySelector('.left .yb-grid');
  if(left)left.outerHTML=grid([firstSlot(),...(people||[]).filter(row=>row.handle.toLowerCase()!==handleOf(view.account).toLowerCase()).slice(0,3).map(profile)]);
 }else if(!root.querySelector('dialog[open]'))redraw();
}

function search(){
 const dialog=document.createElement('dialog');
 dialog.className='yb-search';
 dialog.innerHTML='<header><strong>FIND A TRADER</strong><button aria-label="Close">×</button></header><input type="search" aria-label="X handle" placeholder="@handle" autocomplete="off"><section></section>';
 root.append(dialog);
 const input=dialog.querySelector('input'),list=dialog.querySelector('section');
 const draw=()=>{
  const query=input.value.toLowerCase().trim().replace(/^@/,'');
  const rows=(people||[]).filter(p=>p.handle.toLowerCase().includes(query)).slice(0,25);
  list.innerHTML=rows.map(row=>route(entryURL(row),`@${esc(row.handle)} <em>${esc(row.title)}</em>`)).join('')||
   (failed?'The class could not load.':!people?'Loading…':'No matching entries.');
 };
 input.oninput=draw;
 dialog.querySelector('button').onclick=()=>dialog.close();
 dialog.onclose=()=>dialog.remove();
 draw();dialog.showModal();input.focus();
 if(loading)loading.then(draw);
}

root.addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button||!view)return;
 if(button.hasAttribute('data-turn')){view.page+=Number(button.dataset.turn);redraw()}
 if(button.hasAttribute('data-search'))search();
 if(button.hasAttribute('data-retry'))void loadClass();
});
mobile.addEventListener('change',()=>{
 if(view&&!view.forming&&!view.cover&&!root.querySelector('dialog[open]')){view.page=0;redraw()}
});
export function hideYearbook(){
 view=null;root.hidden=true;root.replaceChildren();
}
export function showYearbook(options){
 root.hidden=false;
 const sameJob=options.job&&options.job.id===view?.job?.id&&options.handle===view.handle&&options.cover===view.cover;
 if(sameJob&&stage(view.job)===stage(options.job))return;
 view={page:sameJob?view.page:0,...options};
 if(sameJob){
  const band=root.querySelector('.yb-band');
  if(band)band.textContent=stage(view.job);
  return;
 }
 redraw();
 if(!options.cover&&(!people||Date.now()-loadedAt>30000||options.bookId))void loadClass();
}
