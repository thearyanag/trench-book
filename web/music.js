// Three correlated arrangements share one clock; linear crossfades preserve the
// common musical layer without the gain bump of an equal-power song crossfade.
const NAMES=['full','light','sparse'];
const BASE='/assets/music/baglore-groove/';
export const MUSIC_LEVEL=.62;
export const MUSIC_FADE_IN=.25;
export const MUSIC_FADE_OUT=.14;

export function arrangementForCard(card){
 const kind=card?.kind;
 if(kind==='special-edition')return 'full';
 if(['thesis','fomo-thesis','reciprocal','fomo-people','conviction','cover'].includes(kind))return 'light';
 if(['ran-after'].includes(kind)||card?.outcome==='loss')return 'sparse';
 const value=kind==='fomo-position'?card.values?.reportedPnl:
  ['breakthrough','small-position'].includes(kind)?card.values?.realized_pnl_usd_gross:null;
 if(value!=null&&Number.isFinite(Number(value)))return Number(value)<0?'sparse':'full';
 return ['best-call','summary','top-five','fomo-top-five','fomo-audience','clean-exit'].includes(kind)?'full':'light';
}

export function rampValue(ramp,time){
 if(time>=ramp.end)return ramp.to;
 if(time<=ramp.start||ramp.end===ramp.start)return ramp.from;
 return ramp.from+(ramp.to-ramp.from)*(time-ramp.start)/(ramp.end-ramp.start);
}

export function createAdaptiveMusic({fetcher=(...args)=>fetch(...args),
 createContext=()=>{const C=globalThis.AudioContext||globalThis.webkitAudioContext;if(!C)throw Error('Audio unavailable');return new C()},
 onChange=()=>{},setTimer=setTimeout,clearTimer=clearTimeout}={}){
 let context,master,buffers,manifest,loading,controller,sources=[],layers=[],suspendTimer;
 let arrangement='light',status='idle',wanted=false,destroyed=false,intent=0;
 const masterRamp={from:0,to:0,start:0,end:0};
 const snapshot=()=>({status,arrangement,playing:!!(wanted&&sources.length&&context?.state==='running'),contextState:context?.state||'idle'});
 const emit=()=>onChange(snapshot());
 function ramp(param,record,target,seconds){
  const now=context.currentTime,from=rampValue(record,now);
  param.cancelScheduledValues(now);param.setValueAtTime(from,now);
  param.linearRampToValueAtTime(target,now+seconds);
  Object.assign(record,{from,to:target,start:now,end:now+seconds});
 }
 function ensureContext(){
  if(!context){context=createContext();master=context.createGain();master.gain.value=0;master.connect(context.destination);context.onstatechange=emit;}
 }
 async function prepare(){
  if(buffers)return;
  if(loading)return loading;
  const requestController=new AbortController();controller=requestController;
  const timeout=setTimer(()=>requestController.abort(),20000);
  status='loading';emit();
  loading=(async()=>{
   const response=await fetcher(BASE+'manifest.json',{signal:requestController.signal});
   if(!response.ok)throw Error('Music unavailable');
   manifest=await response.json();
   if(manifest.version!==1||!Number.isFinite(manifest.duration)||manifest.duration<1||manifest.duration>120||
      !Number.isFinite(manifest.crossfadeSeconds)||manifest.crossfadeSeconds<.1||manifest.crossfadeSeconds>4||
      NAMES.some(name=>manifest.files?.[name]!==name+'.wav'))throw Error('Invalid music');
   const loaded=await Promise.all(NAMES.map(async name=>{
    const res=await fetcher(BASE+manifest.files[name],{signal:requestController.signal});
    if(!res.ok)throw Error('Music unavailable');
    const bytes=await res.arrayBuffer();return context.decodeAudioData(bytes);
   }));
   if(loaded.some(b=>b.numberOfChannels!==2||Math.abs(b.duration-manifest.duration)>.02||Math.abs(b.duration-loaded[0].duration)>.001))throw Error('Music layers are not aligned');
   if(destroyed)return;
   buffers=loaded;status='ready';emit();
  })().catch(error=>{
   requestController.abort();if(!destroyed&&!wanted){status='idle';emit()}throw error;
  }).finally(()=>{
   clearTimer(timeout);loading=null;if(controller===requestController)controller=null;
  });
  return loading;
 }
 function startLayers(){
  if(sources.length)return;
  const when=context.currentTime+.04,loopEnd=Math.min(...buffers.map(b=>b.duration));
  buffers.forEach((buffer,i)=>{
   const source=context.createBufferSource(),gain=context.createGain();
   source.buffer=buffer;source.loop=true;source.loopStart=0;source.loopEnd=loopEnd;
   const value=Number(NAMES[i]===arrangement);gain.gain.value=value;
   source.connect(gain);gain.connect(master);source.start(when,0);
   sources.push(source);layers.push({node:gain,ramp:{from:value,to:value,start:when,end:when}});
  });
 }
 function setCard(card){
  const next=arrangementForCard(card);if(next===arrangement)return;
  arrangement=next;
  layers.forEach((layer,i)=>ramp(layer.node.gain,layer.ramp,Number(NAMES[i]===arrangement),manifest.crossfadeSeconds));
  emit();
 }
 async function play(card){
  if(destroyed)return false;
  wanted=true;const token=++intent;clearTimer(suspendTimer);setCard(card);
  try{
   ensureContext();
   // Resume inside the click/keyboard gesture, before fetching or decoding.
   const resumed=context.resume();await Promise.all([resumed,prepare()]);
   if(destroyed||!wanted||token!==intent)return false;
   if(context.state!=='running')await context.resume();
   if(destroyed||!wanted||token!==intent)return false;
   startLayers();ramp(master.gain,masterRamp,MUSIC_LEVEL,MUSIC_FADE_IN);status='playing';emit();return true;
  }catch{
   if(destroyed||token!==intent)return false;
   controller?.abort();buffers=null;wanted=false;status='error';
   if(context?.state==='running')context.suspend().catch(()=>{});
   emit();return false;
  }
 }
 function pause(){
  if(destroyed)return;
  wanted=false;const token=++intent;clearTimer(suspendTimer);
  if(context){
   ramp(master.gain,masterRamp,0,MUSIC_FADE_OUT);
   suspendTimer=setTimer(()=>{
    if(destroyed||wanted||token!==intent||context.state==='closed')return;
    context.suspend().then(()=>{if(wanted&&!destroyed)context.resume().catch(()=>{});}).catch(()=>{});
   },160);
  }
  if(status==='playing')status='ready';emit();
 }
 function dispose(){
  if(destroyed)return;destroyed=true;wanted=false;++intent;
  clearTimer(suspendTimer);controller?.abort();
  sources.forEach(s=>{try{s.stop()}catch{}s.disconnect()});layers.forEach(l=>l.node.disconnect());
  sources=[];layers=[];master?.disconnect();
  if(context){context.onstatechange=null;context.close().catch(()=>{})}
  buffers=null;status='closed';emit();
 }
 return{play,pause,setCard,dispose,snapshot};
}
