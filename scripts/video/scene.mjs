// Run the same JS templates and record their Web Animation keyframes. This
// adapter only records the declarative calls made by web/motion.js. There is
// no DOM layout, browser, network resource loader or clock in the native path.
import {DOMParser} from '@xmldom/xmldom';
import {createCanvas,GlobalFonts,setTextRenderer} from '@napi-rs/canvas';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

export const kids=node=>Array.from(node.children);
const descendants=node=>Array.from(node.getElementsByTagName('*'));
const animations=new WeakMap();
export const track=node=>animations.get(node);

function svgTree(markup){
 const svg=new DOMParser().parseFromString(markup,'image/svg+xml').documentElement;
 if(svg.getAttribute('data-scrapbook')!=='true')throw Error('Unsupported card template');
 const nodes=descendants(svg);
 for(const el of [svg,...nodes]){
  el.dataset=Object.fromEntries(Array.from(el.attributes).filter(a=>a.name.startsWith('data-'))
      .map(a=>[a.name.slice(5),a.value]));
  el.style={};
  el.animate=(frames,options)=>{
   const effect=compile(frames,options);animations.set(el,effect);
   return {pause(){},cancel(){},effect:{getComputedTiming:()=>({endTime:effect.end})}};
  };
  el.closest=selector=>{
   if(selector!=='[data-motion]')throw Error(selector);
   for(let n=el;n?.tagName;n=n.parentNode)if(n.hasAttribute('data-motion'))return n;
   return null;
  };
 }
 svg.classList={add(){},remove(){}};
 svg.querySelectorAll=s=>{
  if(s==='[data-motion]')return nodes.filter(n=>n.hasAttribute('data-motion'));
  if(s==='[data-ambient="float"]')return nodes.filter(n=>n.dataset.ambient==='float');
  throw Error(s);
 };
 return svg;
}

export async function buildScenes(web,{model,options}){
 setTextRenderer('system');
 for(const [family,file] of Object.entries({Mono:'IBMPlexMono-Medium',Serif:'InstrumentSerif-Italic',Display:'BarlowCondensed-ExtraBold',Sans:'DM-Sans'})){
  if(!GlobalFonts.registerFromPath(path.join(web,'assets/fonts',file+'.ttf'),'Trenchbook '+family))
   throw Error('Font missing: '+file);
 }
 const importWeb=file=>import(pathToFileURL(path.join(web,file)));
 let tree;
 const frame={dataset:{},querySelector:s=>s==='.story-current'?tree:null,querySelectorAll:()=>[],append(){},replaceChildren(el){tree=el}};
 const previous=globalThis.document;
 globalThis.document={createElement(name){
  if(name==='canvas')return createCanvas(2,2);
  if(name==='template')return {content:{},set innerHTML(value){this.content.firstElementChild=svgTree(value)}};
  throw Error('Unexpected element '+name);
 }};
 try{
  const {renderCard}=await importWeb('cards.js');
  const {recapSelection}=await importWeb('recap.js');
  const {makeVideoPlan}=await importWeb('video-plan.js');
  const {createSceneMotion,MOTION}=await importWeb('motion.js');
  const motion=createSceneMotion(frame,{enabled:()=>options.motion,manual:true});
  const cards=recapSelection(model.cards);
  const plan=makeVideoPlan(cards),texts=[];
  if(!plan.frames||plan.duration>300)throw Error('Invalid film duration');
  const scenes=cards.map((card,index)=>{
   const markup=renderCard(card,model,options,{index,total:cards.length,chapters:cards});
   motion.mount(markup,{animate:true});
   const nodes=descendants(tree);
   const text=nodes.filter(n=>n.tagName==='text'&&n.dataset['copy-skip']!=='true')
    .map(n=>n.textContent).join(' ').replace(/\s+/g,' ').trim();
   texts.push({id:card.id,text});
   const end=Math.max(0, ...nodes.map(n=>track(n)?.end||0),index&&options.motion?MOTION.push:0);
   const chapter=plan.chapters[index];
   const samples=Math.min(chapter.frames,1+Math.ceil(end*plan.fps/1000));
   return {svg:tree,incoming:track(tree),chapter,samples};
  });
  return {scenes,plan,texts};
 }finally{
  if(previous===undefined)delete globalThis.document;else globalThis.document=previous;
 }
}

// CSS cubic-bezier easing is evaluated in time (x), not in path parameter t.
const curves=new Map();
function easing(name){
 if(!name||name==='linear')return v=>v;
 if(curves.has(name))return curves.get(name);
 const [x1,y1,x2,y2]=name==='ease-out'?[0,0,.58,1]:name.match(/[-.0-9]+/g).filter(x=>x!=='-').map(Number);
 const bez=(t,a,b)=>3*t*(1-t)*((1-t)*a+t*b)+t*t*t;
 const fn=value=>{
  if(value<=0||value>=1)return value;
  let a=0,b=1;
  for(let i=0;i<18;i++){
   const m=(a+b)*.5;
   if(bez(m,x1,x2)<value)a=m;else b=m;
  }
  return bez((a+b)*.5,y1,y2);
 };
 curves.set(name,fn);return fn;
}
function values(k){
 const v={x:0,y:0,rot:0,sx:1,sy:1,alpha:k.opacity??1};
 for(const [,op,arg] of (k.transform||'').matchAll(/(\w+)\(([^)]+)\)/g)){
  const n=parseFloat(arg);
  switch(op){
   case 'translateX':v.x=n*(arg.includes('%')?5.4:1);break;
   case 'translateY':v.y=n;break;
   case 'rotate':v.rot=n*Math.PI/180;break;
   case 'scale':v.sx=v.sy=n;break;
   case 'scaleX':v.sx=n;break;
   case 'scaleY':v.sy=n;break;
   default:throw Error(op);
  }
 }
 return v;
}
function compile(frames,opts){
 const delay=opts.delay||0,duration=opts.duration,loop=opts.iterations===Infinity;
 const positions=frames.map((k,i)=>k.offset??i/(frames.length-1));
 const properties=frames.map(values),ease=easing(opts.easing);
 const clip=frames[0].clipPath&& (frames[0].clipPath.startsWith('inset(0 100%')?'x':'y');
 const dash=frames[0].strokeDashoffset!=null;
 return {end:loop?Infinity:delay+duration,clip,dash,sample(ms){
  const t=Math.max(0,(ms-delay)/duration);
  // The Web Animations "easing" option warps the effect clock once, before
  // locating the interval between two keyframes (including overshoots).
  const u=ease(loop?t%1:Math.min(1,t));
  let i=0;while(i<frames.length-2&&u>positions[i+1])i++;
  const f=(u-positions[i])/(positions[i+1]-positions[i]);
  const a=properties[i],b=properties[i+1];
  const lerp=k=>a[k]+(b[k]-a[k])*f;
  return {x:lerp('x'),y:lerp('y'),rot:lerp('rot'),sx:lerp('sx'),sy:lerp('sy'),alpha:lerp('alpha'),fraction:f};
 }};
}
