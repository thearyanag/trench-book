import {renderCard} from './cards.js';
import {createSceneMotion} from './motion.js';
import {recapSelection} from './recap.js';
import {makeVideoPlan} from './video-plan.js';

async function boot(){
 const response=await fetch('/__render.json');if(!response.ok)throw Error('Render snapshot unavailable');
 const {model,options}=await response.json();
 await Promise.all([document.fonts.load('800 80px "Trenchbook Display"'),document.fonts.load('500 34px "Trenchbook Sans"'),document.fonts.load('500 24px "Trenchbook Mono"'),document.fonts.load('italic 400 33px "Trenchbook Serif"')]);
 await document.fonts.ready;
 const cards=recapSelection(model.cards),plan=makeVideoPlan(cards),state={amounts:options.amounts,handle:options.handle,timezone:options.timezone};
 const frame=document.getElementById('frame'),motion=createSceneMotion(frame,{enabled:()=>options.motion,manual:true});
 const markup=cards.map((card,index)=>renderCard(card,model,state,{index,total:cards.length,chapters:cards}));
 // Every frame uses local artwork, decoded before the first capture. Failures
 // retain the same initials fallback as the live reader.
 const urls=new Set(markup.flatMap(s=>Array.from(s.matchAll(/<image[^>]+href="([^"]+)"/g),m=>m[1])));
 await Promise.all([...urls].map(async url=>{if(!url.startsWith('/assets/'))throw Error('Artwork must be local');
  const image=new Image();image.src=url;try{await image.decode()}catch{}}));
 let index=-1;
 const texts=markup.map((html,i)=>{const t=document.createElement('template');t.innerHTML=html;
  return {id:cards[i].id,text:[...t.content.querySelectorAll('text:not([data-copy-skip])')].map(n=>n.textContent).join(' ').replace(/\s+/g,' ').trim()};});
 window.bagloreVideo=window.trenchbookVideo={plan,texts,render(number){
  const chapter=plan.chapters.findLast(c=>number>=c.startFrame)||plan.chapters[0];
  if(chapter.index!==index){
   if(index!==chapter.index-1){motion.clear();frame.replaceChildren();
    if(chapter.index>0){motion.mount(markup[chapter.index-1],{animate:false});motion.seek(100000)}}
   motion.mount(markup[chapter.index],{animate:true});index=chapter.index;
   frame.querySelectorAll('image').forEach(image=>image.addEventListener('error',()=>image.closest('[data-logo-image]')?.remove(),{once:true}));
  }
  const still=motion.seek((number-chapter.startFrame)/plan.fps*1000);
  return {index,still};
 }};
}
boot().catch(()=>{window.bagloreVideoError='The video snapshot could not render.'});
