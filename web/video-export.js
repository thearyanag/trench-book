// Only resume a film for the exact recap and playback settings that produced it.
// Older renders remain accessible through their explicit saved-video links.
export function matchesRecap(job,snapshot){
 const options=job.options;
 return !!options&&job.wrapId===snapshot.wrap&&options.snapshotId===snapshot.snapshotId&&
  options.amounts===false&&options.handle===snapshot.handle&&options.music===snapshot.music&&
  options.motion===snapshot.motion&&options.timezone===snapshot.timezone&&
  Array.isArray(options.cards)&&options.cards.length===snapshot.cards.length&&
  options.cards.every((id,i)=>id===snapshot.cards[i]);
}

export function videoControl(job){
 if(!job)return {label:'SAVE FULL VIDEO',icon:'film-strip'};
 if(job.status==='complete')return {label:'DOWNLOAD VIDEO',icon:'download-simple',ready:true};
 if(['failed','interrupted'].includes(job.status))return {label:'RETRY EXPORT',icon:'arrow-clockwise'};
 const progress=Math.min(99,Math.max(0,Math.floor(Number(job.progress)||0)));
 return {label:job.status==='queued'?'QUEUED':`EXPORTING ${progress}%`,icon:'film-strip',busy:true,progress};
}

export function createRecapExport({button,api,authFetch,prepare,toast,onDownload}){
 let current=null,version=0,timer,download,savedJobs=[],attempted=false;
 function paint({label,icon,busy=false,ready=false,progress=0}){
  button.disabled=busy;
  button.dataset.state=ready?'ready':busy?'busy':'idle';
  button.style.setProperty('--video-progress',progress+'%');
  const image=button.querySelector('img'),src='/assets/icons/'+icon+'.svg';
  if(image.getAttribute('src')!==src)image.src=src;
  if(button.lastChild.textContent!==label)button.lastChild.textContent=label;
 }
 function reset(){
  ++version;
  clearTimeout(timer);
  download?.abort();
  current=null;savedJobs=[];attempted=false;
  paint(videoControl(null));
 }
 function track(job,epoch,failures=0){
  const index=savedJobs.findIndex(row=>row.id===job.id);
  if(index<0)savedJobs.unshift(job);
  else savedJobs[index]=job;
  current=job;
  const control=videoControl(job);
  paint(control);
  if(!control.busy)return;
  timer=setTimeout(async()=>{
   if(epoch!==version)return;
   if(document.hidden){track(job,epoch,failures);return}
   try{
    const next=await api('/api/me/exports/'+encodeURIComponent(job.id));
    if(epoch===version)track(next,epoch);
   }catch{
    if(epoch!==version)return;
    if(failures<2){track(job,epoch,failures+1);return}
    paint({label:'CHECK PROGRESS',icon:'arrow-clockwise'});
    if(!job.background)toast('Couldn’t check the video. Tap to reconnect.');
   }
  },1500*(failures+1));
 }
 function resume(snapshot,jobs=[],explicit){
  reset();
  savedJobs=jobs;
  const job=explicit||jobs.find(j=>matchesRecap(j,snapshot)&&(j.currentRenderer||['queued','rendering'].includes(j.status)));
  if(job)track(job,version);
 }
 async function fetchFile(job,signal){
   const response=await authFetch(job.downloadUrl,{signal});
   if(!response.ok||!response.headers.get('Content-Type')?.startsWith('video/mp4'))throw Error();
   const file=await response.blob();
   if(!file.size||job.bytes&&file.size!==job.bytes)throw Error();
   return file;
 }
 async function saveFile(job,epoch){
  paint({label:'DOWNLOADING…',icon:'download-simple',busy:true});
  download=new AbortController();
  try{
   const file=await fetchFile(job,download.signal);
   if(epoch!==version)return;
   const link=document.createElement('a');
   const url=URL.createObjectURL(file);
   link.href=url;link.download=job.filename;
   document.body.append(link);link.click();link.remove();
   setTimeout(()=>URL.revokeObjectURL(url),30000);
   if(job.wrapId?.startsWith('book-'))onDownload?.();
  }catch{
   if(epoch===version)toast('Download failed. Tap Download video to retry.');
  }finally{
   if(epoch===version){download=null;paint(videoControl(job))}
  }
 }
 function whileWatching(snapshot,index){
  if(index<2||attempted||current||button.disabled||!snapshot.wrap.startsWith('book-'))return;
  attempted=true;
  return start(snapshot,true);
 }
 async function activate(snapshot){
  if(button.disabled)return;
  const epoch=version;
  if(current?.status==='complete')return saveFile(current,epoch);
  if(current&&videoControl(current).busy){track(current,epoch);return}
  return start(snapshot,false);
 }
 async function start(snapshot,background){
  const epoch=version;
  paint({label:'STARTING…',icon:'film-strip',busy:true});
  try{
   await prepare();
   if(epoch!==version)return;
   const job=await api('/api/me/exports',background?{...snapshot,background:true}:snapshot);
   if(epoch===version)track(job,epoch);
  }catch(error){
   if(epoch!==version)return;
   paint(videoControl(current));
   // A full queue or a preference change must never interrupt playback.
   if(!background)toast(error.message||'Video couldn’t start. Try again.');
  }
 }
 return {activate,whileWatching,resume,reset,get ready(){return current?.status==='complete'?current:null},fetchFile};
}
