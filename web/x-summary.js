import {duration,engraving,esc,fitted,money,paperGrain,pct,THEMES} from './cards.js';
import {personalRecapStories} from './recap.js';

export function renderXSummary(wrap,cards,state){
 const th=THEMES.obsidian,summary=cards.find(c=>c.kind==='summary')?.values||{};
 const cover=cards.find(c=>c.kind==='cover')?.values||{};
 const isFomo=wrap.sourceType==='fomo',stats=wrap.stats||{};
 const count=n=>Number(n).toLocaleString('en-US');
 const text=(value,x,y,size,{family='Mono',fill=th.ink,width=0,anchor='start',tracking=0}={})=>{
  const weight=family==='Display'?800:500;
  const available=width?Math.max(1,width-String(value).length*tracking):0;
  return `<text x="${x}" y="${y}" fill="${fill}" font-family="Trenchbook ${family}" font-weight="${weight}" font-size="${fitted(value,size,available,family,weight)}" text-anchor="${anchor}" letter-spacing="${tracking}">${esc(value)}</text>`;
 };
 const rule=(x1,y1,x2,y2)=>`<path d="M${x1} ${y1}L${x2} ${y2}" stroke="${th.ink}" stroke-opacity=".55"/>`;
 const picture=(url,id,cx,cy,r)=>{
  if(!url)return '';
  return `<defs><clipPath id="x-${id}"><circle cx="${cx}" cy="${cy}" r="${r}"/></clipPath></defs><g data-logo-image="true"><image href="${esc(url)}" x="${cx-r}" y="${cy-r}" width="${r*2}" height="${r*2}" clip-path="url(#x-${id})" preserveAspectRatio="xMidYMid slice"/><circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${th.ink}" stroke-opacity=".55"/></g>`;
 };
 const rank=cards.find(c=>c.kind==='fomo-audience')?.values?.rank;
 const editions=wrap.specialEditionsUnlocked?.length||0;
 const badge=rank?`TOP ${rank} ALL-TIME · FOMO`:summary.socialBadgeLabel?.toUpperCase()|| (editions?`${editions} SPECIAL EDITION${editions===1?'':'S'} UNLOCKED`:'');
 const avatar=state.handle?wrap.profile.avatarUrl:null;
 const handle=state.handle?wrap.profile.handle:'TRADER';
 const totals=isFomo?[[summary.positions??cover.positions??stats.positions,'POSITIONS CLOSED'],[summary.tokens??cover.tokens??stats.tokens,'TOKENS TRADED']]:[[stats.swaps,'TRADES'],[stats.activeDays,'ACTIVE DAYS']];
 const exhibits=isFomo?[
  summary.highlight&&{...summary.highlight,label:summary.recapAligned?'FEATURED WIN':'BIGGEST WIN',type:'money',value:summary.highlight.reportedPnl},
  summary.toughest&&{...summary.toughest,label:summary.recapAligned?'FEATURED LOSS':'BIGGEST LOSS',type:'money',value:summary.toughest.reportedPnl}
 ].filter(Boolean):summary.stories||personalRecapStories(cards);
 const source=isFomo?'FOMO':wrap.sourceType==='personal'?'WALLET · PUBLIC PROFILES':'WALLET · SOLANA';
 let body=picture(avatar,'profile',77,168,32)+text(handle,avatar?123:44,191,64,{family:'Display',width:avatar?351:430});
 if(badge)body+=`<rect x="44" y="218" width="430" height="53" rx="4" fill="none" stroke="${th.ink}" stroke-opacity=".65"/>`+text(badge,259,251,21,{anchor:'middle',width:402});
 totals.forEach(([value,label],i)=>{
  if(value==null)return;
  const y=457+i*244;
  body+=text(count(value),44,y,183,{family:'Display',width:420})+text(label,47,y+47,26,{width:420,tracking:1});
 });
 body+=rule(44,538,474,538);
 if(!isFomo&&(stats.publicCalls??stats.tokens)!=null)body+=text(stats.publicCalls!=null?`${count(stats.publicCalls)} PUBLIC CALLS`:`${count(stats.tokens)} TOKENS TRADED`,47,796,21,{fill:th.soft});
 exhibits.slice(0,2).forEach((item,i)=>{
  if(item.value==null)return;
  const y=175+i*335,isLoss=item.type==='money'&&Number(item.value)<0,color=isLoss?th.loss:th.gain;
  const value=item.type==='money'?money(item.value,state.amounts,true):item.type==='multiple'?Number(item.value).toFixed(2)+'×':item.type==='duration'?duration(Number(item.value)):count(item.value)+' TRADES';
  const logo=item.token?.logoUrl,x=logo?752:526;
  body+=picture(logo,'token-'+i,623,y+108,88)+`<circle cx="${x+9}" cy="${y-10}" r="8" fill="${color}"/>`
   +text(item.label.toUpperCase(),x+30,y,29,{width:1535-x-30,tracking:1})
   +text(item.token?.label,x,y+62,55,{family:'Display',width:1535-x})
   +text(value,x,y+189,130,{family:'Display',fill:color,width:1535-x});
  if(item.returnRatio!=null)body+=text(pct(item.returnRatio),x,y+239,35,{width:1535-x});
  if(i===0&&exhibits.length>1)body+=rule(518,450,1556,450);
 });
 return `<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900" role="img"><title>TRENCHBOOK · 2026 on record</title><rect width="1600" height="900" fill="${th.bg}"/>${paperGrain('x-grain',1600,900)}${engraving('/assets/art/core/columns.png',1120,440,459,439,.16)}<rect x="12" y="12" width="1576" height="876" fill="none" stroke="${th.ink}" stroke-opacity=".25"/>${text('TRENCHBOOK',44,86,67,{family:'Display',width:400})}<rect x="425" y="33" width="112" height="56" fill="none" stroke="${th.ink}"/>${text('2026',481,72,34,{anchor:'middle'})}${text('2026 ON RECORD · VERIFIED',1556,69,23,{anchor:'end',tracking:3})}${rule(44,108,1556,108)}${rule(497,123,497,807)}${body}${rule(44,822,1556,822)}${text(source+' · 2026',44,861,22,{tracking:3})}${text('TRENCHBOOK.XYZ',1556,861,22,{anchor:'end',tracking:3})}</svg>`;
}
