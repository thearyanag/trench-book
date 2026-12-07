import {makeVideoPlan} from './video-plan.js';
import {authFetch} from './auth.js';

export const videoLength=seconds=>{const n=Math.round(seconds);return `${Math.floor(n/60)}:${String(n%60).padStart(2,'0')}`};

export function createVideoExporter({getSnapshot,pause,toast}){
 const $=id=>document.getElementById(id),dialog=$('video-dialog'),preview=$('video-preview');
 let active=null,requestKey=null,timer,abort,disposed=false,suspended=false,pollFailures=0;
 const phases={preparing:'Preparing your cards',rendering:'Animating your story',soundtrack:'Adding your soundtrack',complete:'Your video is ready'};
 async function request(url,options){
  abort=new AbortController();const timeout=setTimeout(()=>abort.abort(),15000);
  try{const response=await authFetch(url,{...options,signal:abort.signal});const data=await response.json();
   if(!response.ok)throw Error(data.error||'Your video couldn’t be prepared.');return data;
  }finally{clearTimeout(timeout)}
 }
 function progress(job){
  active=job;$('video-progress').hidden=false;$('video-progress').value=job.progress;
  $('video-state').textContent=job.status==='failed'?job.error:(phases[job.phase]||'Preparing your video')+(job.status==='complete'?'':` · ${job.progress}%`);
  $('video-create').hidden=job.status==='complete';$('video-create').disabled=!['failed','complete'].includes(job.status);
  $('video-create').textContent=job.status==='failed'?'Try again':'Create video';
  $('video-options').hidden=job.status!=='failed';
  $('video-another').hidden=job.status!=='complete';
  if(job.status==='complete'){
   preview.src=job.videoUrl;preview.poster=job.posterUrl;preview.hidden=false;
   $('video-download').href=job.downloadUrl;$('video-download').download=job.filename;$('video-download').hidden=false;
   $('video-state').textContent=`Your video is ready · ${videoLength(job.duration)}`;
   if(!dialog.open)toast('Your wrap video is ready. Open Save full wrap to download it.');
  }
 }
 async function poll(){
  if(disposed||suspended||!active)return;
  try{const job=await request('/api/exports/'+encodeURIComponent(active.id));if(disposed)return;
   pollFailures=0;progress(job);if(!['complete','failed'].includes(job.status))timer=setTimeout(poll,1000);
  }catch{
   if(disposed||suspended)return;
   if(++pollFailures<3){timer=setTimeout(poll,2000);return}
   active.status='failed';$('video-state').textContent='The progress check couldn’t connect. Tap Try again to reconnect.';
   $('video-create').disabled=false;$('video-create').textContent='Try again';
  }
 }
 function open(){
  const snapshot=getSnapshot();if(!snapshot)return;pause();
  if(active&&!['failed','complete'].includes(active.status)){dialog.showModal();return}
  const same=requestKey===JSON.stringify(snapshot.options);
  if(same&&active?.status==='complete'){dialog.showModal();return}
  active=null;preview.pause();preview.removeAttribute('src');preview.hidden=true;
  $('video-another').hidden=true;
  $('video-download').hidden=true;$('video-progress').hidden=true;$('video-options').hidden=false;
  $('video-create').hidden=false;$('video-create').disabled=false;$('video-create').textContent='Create video';
  $('video-music').checked=snapshot.options.music;$('video-motion').checked=snapshot.options.motion;
  const plan=makeVideoPlan(snapshot.cards);
  $('video-details').textContent=`${snapshot.cards.length} cards · ${videoLength(plan.duration)} · 1080 × 1920 MP4`;
  $('video-privacy').textContent=[snapshot.options.amounts?'Dollar amounts shown':'Dollar amounts hidden',snapshot.options.handle?'Your handle shown':'Your handle hidden'].join(' · ');
  $('video-state').textContent='Export your selected cards as a vertical video.';dialog.showModal();
 }
 async function create(){
  const snapshot=getSnapshot();if(!snapshot)return;
  const options={...snapshot.options,music:$('video-music').checked,motion:$('video-motion').checked};
  requestKey=JSON.stringify(snapshot.options);clearTimeout(timer);pollFailures=0;
  $('video-create').disabled=true;$('video-state').textContent='Preparing your video…';
  try{const job=await request('/api/exports',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(options)});
   if(disposed)return;progress(job);if(!['complete','failed'].includes(job.status))timer=setTimeout(poll,500);
  }catch(error){if(disposed)return;$('video-state').textContent=error.message;$('video-create').disabled=false;$('video-create').textContent='Try again';}
 }
 for(const id of ['export-video','mobile-video','overview-video'])$(id).addEventListener('click',open);
 $('video-create').addEventListener('click',create);
 $('video-another').addEventListener('click',()=>{active=null;requestKey=null;dialog.close();open()});
 dialog.addEventListener('close',()=>preview.pause());
 document.addEventListener('visibilitychange',()=>{if(document.hidden)preview.pause()});
 window.addEventListener('pagehide',event=>{suspended=true;disposed=!event.persisted;clearTimeout(timer);abort?.abort();preview.pause()});
 window.addEventListener('pageshow',event=>{if(event.persisted){suspended=false;if(active&&!['complete','failed'].includes(active.status))timer=setTimeout(poll,0)}});
 return {open};
}
