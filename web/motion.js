// Trenchbook choreography, informed by the reference study's reading order and timing.
// Animations affect presentation only: the underlying SVG always contains the final poster.
export const MOTION={
 enter:650,stagger:100,bodyDelay:800,bodyFade:770,push:380,art:620,
 out:'cubic-bezier(.3,.95,.85,1)',pushEase:'cubic-bezier(.24,.55,.37,1)',
 inOut:'cubic-bezier(.65,0,.35,1)',exit:'cubic-bezier(.5,0,.9,.4)'
};
export const storyDuration=kind=>({cover:5600,'special-edition':7200,'top-five':7600,thesis:9000,'fomo-thesis':10000,'best-call':7200,reciprocal:7000,'fomo-people':7600}[kind]||6500);

export function createSceneMotion(frame,{enabled=()=>true,manual=false}={}){
 const finite=new Set(),loops=new Set();let current=null,paused=false;
 const prepare=(el,origin='center')=>{el.style.transformBox='fill-box';el.style.transformOrigin=origin};
 function animate(el,frames,options={},loop=false,onDone){
  const animation=el.animate(frames,{duration:MOTION.enter,easing:MOTION.out,fill:'both',...options});
  const collection=loop?loops:finite;collection.add(animation);
  if(manual){animation.pause();return animation;}
  animation.finished.then(()=>{
   collection.delete(animation);animation.cancel();onDone?.();
   if(!finite.size&&current?.isConnected)frame.dataset.motionPhase='resting';
  },()=>collection.delete(animation));
  return animation;
 }
 function clear(){
  for(const a of [...finite,...loops])a.cancel();finite.clear();loops.clear();
  frame.querySelectorAll('.story-outgoing').forEach(el=>el.remove());
 }
 function mount(markup,{animate:reveal=true,direction=1}={}){
  const previous=frame.querySelector('.story-current');clear();
  const template=document.createElement('template');template.innerHTML=markup;
  const svg=template.content.firstElementChild;current=svg;paused=false;svg.classList.add('story-current');
  frame.replaceChildren(svg);frame.dataset.motion=enabled()?'on':'off';frame.dataset.motionPhase='resting';
  if(!enabled()||typeof svg.animate!=='function')return;
  if(reveal){
   frame.dataset.motionPhase='entering';
   if(previous){
    previous.classList.remove('story-current');previous.classList.add('story-outgoing');
    previous.setAttribute('aria-hidden','true');previous.removeAttribute('aria-labelledby');frame.append(previous);
    animate(previous,[{transform:'translateX(0)'},{transform:`translateX(${-direction*100}%)`}],
      {duration:MOTION.push,easing:MOTION.pushEase},false,()=>previous.remove());
    animate(svg,[{transform:`translateX(${direction*100}%)`},{transform:'translateX(0)'}],{duration:MOTION.push,easing:MOTION.pushEase});
   }
   const counters={};
   for(const el of svg.querySelectorAll('[data-motion]')){
    const role=el.dataset.motion,parent=el.parentElement.closest('[data-motion]');
    if(role==='ambient'||parent&&svg.contains(parent))continue;
    const order=el.dataset.order===undefined?(counters[role]||0):Number(el.dataset.order);counters[role]=(counters[role]||0)+1;
    if(role==='print'){
     prepare(el);
     animate(el,[
      {opacity:0,transform:'translateY(-30px) rotate(-5deg) scale(1.1)'},
      {opacity:1,transform:'translateY(3px) rotate(.6deg) scale(.99)',offset:.76},
      {opacity:1,transform:'none'}
     ],{delay:290+order*145,duration:500});
    }else if(role==='receipt'||role==='tape'){
     const tape=role==='tape';
     animate(el,[{clipPath:tape?'inset(0 100% 0 0)':'inset(0 0 100% 0)'},{clipPath:'inset(0)'}],
      {delay:tape?705+order*145:250,duration:tape?235:525,easing:MOTION.inOut});
    }else if(role==='pencil'){
     animate(el,[{strokeDasharray:'1 1',strokeDashoffset:'1'},{strokeDasharray:'1 1',strokeDashoffset:'0'}],
      {delay:835+order*100,duration:450,easing:'ease-out'});
    }else if(role==='stamp'){
     prepare(el);
     animate(el,[{opacity:0,transform:'rotate(-7deg) scale(1.45)'},{opacity:1,transform:'scale(.95)',offset:.75},{transform:'none'}],
      {delay:1050,duration:280});
    }else if(role==='headline'){
     animate(el,[{opacity:0,transform:'translateY(42px)'},{opacity:1,transform:'translateY(0)'}],{delay:90+order*MOTION.stagger});
    }else if(role==='metric'){
     prepare(el);animate(el,[{opacity:0,transform:'translateY(24px) scale(.84)'},{opacity:1,transform:'translateY(0) scale(1)'}],{delay:450+order*90});
    }else if(role==='hero'||role==='art'||role==='badge'){
     prepare(el);const start=role==='art'?'translateY(16px) scale(.96)':role==='hero'?'scale(.5) rotate(-8deg)':'scale(.8)';
     animate(el,[{opacity:0,transform:start},{opacity:1,transform:role==='art'?'translateY(0) scale(1)':'scale(1) rotate(0deg)'}],{duration:MOTION.art,delay:300+order*100});
    }else if(role==='row'){
     animate(el,[{opacity:0,transform:'translateX(22px)'},{opacity:1,transform:'translateX(0)'}],{delay:450+order*MOTION.stagger});
    }else if(role==='bar'){
     const vertical=el.dataset.axis==='y';prepare(el,vertical?'center bottom':'left center');
     animate(el,[{transform:vertical?'scaleY(0)':'scaleX(0)'},{transform:vertical?'scaleY(1)':'scaleX(1)'}],{delay:650+order*Number(el.dataset.stagger||(vertical?20:140))});
    }else if(role==='trace'){
     const steps=Number(el.dataset.steps)||1,step=Number(el.dataset.step)||0;
     animate(el,[{strokeDasharray:'1 1',strokeDashoffset:'1'},{strokeDasharray:'1 1',strokeDashoffset:'0'}],
       {duration:1100/steps,delay:700+step/steps*1100,easing:'linear'});
    }else if(role==='dot'){
     prepare(el);animate(el,[{opacity:0,transform:'scale(.25)'},{opacity:1,transform:'scale(1)'}],{duration:300,delay:el.dataset.at==='end'?1800:700});
    }else{
     animate(el,[{opacity:0},{opacity:1}],{duration:role==='area'?500:MOTION.bodyFade,delay:role==='area'?1300:MOTION.bodyDelay,easing:'linear'});
    }
   }
  }
  // Moving art sits inside a separate entrance wrapper so the two transforms never replace each other.
  for(const el of svg.querySelectorAll('[data-ambient="float"]')){
   prepare(el);
   animate(el,[
    {transform:'translateY(0px)'},{transform:'translateY(-5px)',offset:.5},{transform:'translateY(0px)'}
   ],{duration:4200,iterations:Infinity,delay:reveal?1100:0,easing:MOTION.inOut},true);
  }
 }
 function pause({settle=true}={}){
  paused=true;
  if(settle){
   for(const a of [...finite]){try{a.finish()}catch{}a.cancel()}finite.clear();
   frame.querySelectorAll('.story-outgoing').forEach(el=>el.remove());frame.dataset.motionPhase='resting';
  }else{
   for(const a of finite)a.pause();frame.dataset.motionPhase='paused';
  }
  for(const a of loops)a.pause();
 }
 function resume(){
  if(!enabled())return;
  paused=false;
  for(const a of [...finite,...loops])if(a.playState==='paused')a.play();
  frame.dataset.motionPhase=finite.size?'entering':'resting';
 }
 function seek(milliseconds){
  for(const animation of [...finite,...loops]){
   animation.pause();animation.currentTime=Math.min(Math.max(0,milliseconds),animation.effect.getComputedTiming().endTime);
  }
  return !loops.size&&[...finite].every(a=>milliseconds>=a.effect.getComputedTiming().endTime);
 }
 return{mount,clear,pause,resume,seek,isPaused:()=>paused};
}
