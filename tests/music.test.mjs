import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {arrangementForCard,createAdaptiveMusic} from '../web/music.js';

const manifest={version:1,duration:18,crossfadeSeconds:1.15,files:{full:'full.wav',light:'light.wav',sparse:'sparse.wav'}};
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve}};
function fixture({fetchOverride,decodeOverride}={}){
 const timers=new Map(),requests=[],gains=[],sources=[];let timer=0,contexts=0;
 const context={state:'suspended',currentTime:10,destination:{},
  async resume(){this.state='running';this.onstatechange?.()},
  async suspend(){this.state='suspended';this.onstatechange?.()},
  async close(){this.state='closed'},
  async decodeAudioData(bytes){return decodeOverride?decodeOverride(bytes):{duration:18,numberOfChannels:2}},
  createGain(){const events=[];const node={gain:{value:1,cancelScheduledValues(t){events.push(['cancel',t])},
   setValueAtTime(v,t){this.value=v;events.push(['set',v,t])},linearRampToValueAtTime(v,t){events.push(['ramp',v,t])}},
   events,connect(){},disconnect(){}};gains.push(node);return node},
  createBufferSource(){const node={starts:[],stopped:false,connect(){},disconnect(){},start(...args){this.starts.push(args)},stop(){this.stopped=true}};sources.push(node);return node}
 };
 const fetcher=async(url,options)=>{
  requests.push(url);
  if(fetchOverride){const reply=await fetchOverride(url,options);if(reply)return reply}
  return {ok:true,json:async()=>manifest,arrayBuffer:async()=>new Uint8Array([requests.length]).buffer};
 };
 const engine=createAdaptiveMusic({fetcher,createContext:()=>{contexts++;return context},
  setTimer:(fn,ms)=>{const id=++timer;timers.set(id,{fn,ms});return id},clearTimer:id=>timers.delete(id)});
 return {engine,context,gains,sources,requests,get contexts(){return contexts},
  flushPause(){for(const [id,t]of [...timers])if(t.ms===160){timers.delete(id);t.fn()}}};
}
const card=(kind,values={},extra={})=>({kind,values,...extra});

test('actual selected personal cards map to a supported mix including the losing trade',()=>{
 const model=JSON.parse(fs.readFileSync(new URL('../outputs/baglore-aryan-perplexity-2026-12-06/after.json',import.meta.url)));
 const mixes=model.defaultSelection.map(id=>arrangementForCard(model.cards.find(c=>c.id===id)));
 assert.deepEqual(mixes,['light','light','full','light','full','sparse','light','sparse','light','full']);
 assert.equal(arrangementForCard(card('fomo-position',{reportedPnl:'0'})),'full');
 assert.equal(arrangementForCard(card('fomo-position',{reportedPnl:null})),'light');
 assert.equal(arrangementForCard(card('fomo-top-five',{}, {outcome:'loss'})),'sparse');
});
test('one gesture loads once and starts every arrangement on the identical clock and loop interval',async()=>{
 const f=fixture();assert.equal(f.contexts,0);
 assert.equal(await f.engine.play(card('best-call')),true);
 assert.equal(f.contexts,1);assert.equal(f.requests.length,4);assert.equal(f.sources.length,3);
 assert.deepEqual(f.sources.map(s=>s.starts),[[[10.04,0]],[[10.04,0]],[[10.04,0]]]);
 assert.ok(f.sources.every(s=>s.loop&&s.loopStart===0&&s.loopEnd===18));
 await f.engine.play(card('fomo-thesis'));assert.equal(f.requests.length,4);assert.equal(f.sources.length,3);
 f.engine.dispose();
});
test('interrupted correlated crossfades hold their interpolated gain and maintain unity total',async()=>{
 const f=fixture();await f.engine.play(card('best-call'));
 f.context.currentTime=11;f.engine.setCard(card('fomo-thesis'));
 f.context.currentTime=11.575;f.engine.setCard(card('fomo-position',{reportedPnl:-10}));
 const held=f.gains.slice(1).map(g=>g.events.filter(e=>e[0]==='set').at(-1)[1]);
 assert.ok(Math.abs(held[0]-.5)<1e-9);assert.ok(Math.abs(held[1]-.5)<1e-9);assert.equal(held[2],0);
 assert.ok(Math.abs(held.reduce((a,b)=>a+b,0)-1)<1e-9);
 assert.equal(f.sources.length,3);assert.equal(f.engine.snapshot().arrangement,'sparse');f.engine.dispose();
});
test('muting while buffers are loading cannot start music when the request finishes',async()=>{
 const gate=deferred();const f=fixture({decodeOverride:async()=>{await gate.promise;return {duration:18,numberOfChannels:2}}});
 const pending=f.engine.play(card('summary'));f.engine.pause();gate.resolve();
 assert.equal(await pending,false);assert.equal(f.sources.length,0);
 assert.equal(await f.engine.play(card('summary')),true);assert.equal(f.sources.length,3);assert.equal(f.requests.length,4);f.engine.dispose();
});
test('pause and resume keep the existing synchronized sources instead of restarting the tune',async()=>{
 const f=fixture();await f.engine.play(card('cover'));f.context.currentTime=17;
 f.engine.pause();f.flushPause();await Promise.resolve();assert.equal(f.context.state,'suspended');
 await f.engine.play(card('best-call'));assert.equal(f.context.state,'running');assert.equal(f.sources.length,3);
 assert.ok(f.sources.every(s=>s.starts.length===1));f.engine.dispose();
});
test('a late suspend cannot silence a newer play request',async()=>{
 const f=fixture();await f.engine.play(card('cover'));const gate=deferred();
 f.context.suspend=async()=>{await gate.promise;f.context.state='suspended'};
 f.engine.pause();f.flushPause();await f.engine.play(card('summary'));gate.resolve();
 await Promise.resolve();await Promise.resolve();await Promise.resolve();
 assert.equal(f.context.state,'running');assert.equal(f.sources.length,3);f.engine.dispose();
});
test('a failed asset load is retryable and cannot leave partial playback',async()=>{
 let fail=true;const f=fixture({fetchOverride:async url=>url.endsWith('light.wav')&&fail?{ok:false}:null});
 assert.equal(await f.engine.play(card('cover')),false);assert.equal(f.engine.snapshot().status,'error');assert.equal(f.sources.length,0);
 fail=false;assert.equal(await f.engine.play(card('cover')),true);assert.equal(f.sources.length,3);f.engine.dispose();
});
test('unaligned decoded layers are rejected before any sound starts',async()=>{
 let n=0;const f=fixture({decodeOverride:async()=>({duration:++n===2?17:18,numberOfChannels:2})});
 assert.equal(await f.engine.play(card('summary')),false);assert.equal(f.sources.length,0);f.engine.dispose();
});
test('disposal during loading releases the context and prevents late source creation',async()=>{
 const gate=deferred();const f=fixture({decodeOverride:async()=>{await gate.promise;return {duration:18,numberOfChannels:2}}});
 const pending=f.engine.play(card('summary'));f.engine.dispose();gate.resolve();
 assert.equal(await pending,false);assert.equal(f.context.state,'closed');assert.equal(f.sources.length,0);
 assert.equal(await f.engine.play(card('summary')),false);
});
