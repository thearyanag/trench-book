import {storyDuration} from './motion.js';
import {arrangementForCard,MUSIC_LEVEL,MUSIC_FADE_IN,MUSIC_FADE_OUT} from './music.js';

export function makeVideoPlan(cards){
 const fps=30;let cursor=0;
 const chapters=cards.map((card,index)=>{
  const frames=Math.round(storyDuration(card.kind)/1000*fps);
  const row={id:card.id,title:card.title,index,startFrame:cursor,frames,start:cursor/fps,duration:frames/fps,
   arrangement:arrangementForCard(card)};cursor+=frames;return row;
 });
 return {width:1080,height:1920,fps,frames:cursor,duration:cursor/fps,chapters,
  music:{level:MUSIC_LEVEL,fadeIn:MUSIC_FADE_IN,fadeOut:MUSIC_FADE_OUT}};
}
