// Only selected chapters can contribute highlights. A price peak isn't a return.
export const hasNumber=n=>n!=null&&String(n).trim()!==''&&Number.isFinite(Number(n));
export function walletReturn(card){
 const spend=Number(card.entrySpend),gain=card.values.realized_pnl_usd_gross;
 return Number.isFinite(spend)&&spend>0&&hasNumber(gain)?Number(gain)/spend:null;
}

export function shareQuote(value,options){
 const quote=String(value||'').trim();
 if(!options.handle&&quote.includes('@'))return '';
 if(!options.amounts&&/(?:\$\s*[\d.,]|\bUSD\b|\d\s*(?:dollars?|\$))/i.test(quote))return '';
 return quote;
}

function positionRows(cards){
 return cards.flatMap(c=>{
  if(c.kind==='fomo-top-five')return c.positions||[];
  if(c.kind==='fomo-position'||c.kind==='fomo-thesis'||c.kind==='thesis'||(c.kind==='special-edition'&&c.values.sourceKind==='fomo')){
   return [c.storyPosition||{token:c.token,...c.values}];
  }
  return [];
 }).filter(p=>p.token?.label&&hasNumber(p.returnRatio)&&hasNumber(p.reportedPnl)
   &&Math.sign(Number(p.returnRatio))===Math.sign(Number(p.reportedPnl)));
}

function featuredFacts(cards,stats,options,{pct,duration,integer,eventDate}){
 const find=kind=>cards.find(c=>c.kind===kind);
 const hold=find('conviction'),call=find('best-call'),social=find('fomo-people')||find('reciprocal');
 const mutuals=(social?.values.profiles||[]).filter(p=>p.handle).slice(0,3);
 const repeat=find('fomo-repeat')||find('fomo-returning')||find('returning');
 const soulmate=find('soulmate'),audience=find('fomo-audience'),seasons=find('fomo-seasons');
 const holdTime=hold?.values.holding_seconds_in_period,days=Math.floor(holdTime/86400);
 const neutral=cards.some(c=>c.factualCopy);
 let title=['ON','RECORD.'],subtitle='My year in the trenches.';
 if(hold?.token&&holdTime>0){
  if(days>=30&&!neutral)title=['THE','BELIEVER.'];
  subtitle=`${days>=1?days+(days===1?' day':' days'):duration(holdTime)} in ${hold.token.label}.`;
 }else if(repeat?.token){
  if(!neutral)title=['THE','REGULAR.'];
  subtitle=audience?.values.rank?`Top ${integer(audience.values.rank)} on Fomo, all time.`:'Back for another round.';
 }else if(soulmate?.token&&hasNumber(soulmate.values.active_days)){
  const days=soulmate.values.active_days;
  subtitle=`${integer(days)} ${Number(days)===1?'day':'days'} trading ${soulmate.token.label}.`;
 }else if(call&&!neutral){
  title=['THE','CALLER.'];subtitle='My calls, on record.';
 }else if(audience?.values.rank){
  subtitle=`Top ${audience.values.rank} on Fomo, all time.`;
 }

 const positions=positionRows(cards);
 const results=[];
 for(const sign of [1,-1]){
  const p=positions.filter(row=>Number(row.reportedPnl)*sign>0)
   .sort((a,b)=>Math.abs(Number(b.reportedPnl))-Math.abs(Number(a.reportedPnl)))[0];
  if(p)results.push({label:sign>0?'FOMO WIN':'FOMO LOSS',token:p.token,value:pct(p.returnRatio),sign});
 }

 const facts=[];
 function add(label,token,value,detail='',sign=0){
  if(token?.label&&value)facts.push({label,token,value,detail,sign});
 }
 if(call&&hasNumber(call.values.peak)&&Number(call.values.peak)>0){
  const quote=shareQuote(call.values.quote,options);
  add('MY PUMP CALL',call.token,Number(call.values.peak).toFixed(2)+'×',
   quote?'“'+(quote.length>38?quote.slice(0,37).trimEnd()+'…':quote)+'”':'On the record.',1);
 }
 if(repeat)add(repeat.kind==='returning'?'FULL EXITS':'FOMO POSITIONS',repeat.token,integer(repeat.values.count??repeat.values.full_exit_cycles));
 if(soulmate)add('WALLET TRADES',soulmate.token,integer(soulmate.values.swap_transactions));
 for(const card of cards){
  const v=card.values;
  if(card.kind==='breakthrough'||card.kind==='small-position'){
   const ratio=walletReturn(card);
   if(hasNumber(ratio))add('WALLET GAIN',card.token,pct(ratio),'Before fees · vs. entry spend',Math.sign(ratio));
  }
  if(card.kind==='ran-after'&&hasNumber(v.hypothetical_price_change))add('AFTER MY EXIT',card.token,pct(v.hypothetical_price_change),'Price change after selling',1);
  if(card.kind==='drawdown'&&hasNumber(v.post_exit_decline))add('AFTER MY EXIT',card.token,pct(-Math.abs(v.post_exit_decline)),'Price drop after selling',-1);
  if(card.kind==='opening-trade'&&v.at)add('FIRST TRADE',card.token,eventDate(v.at).toUpperCase());
  if(card.kind==='top-five')for(const t of card.tokens.slice(0,3))add('WALLET TRADES',t,integer(t.swap_transactions));
 }
 const usable=facts.filter((f,i)=>facts.findIndex(other=>(other.token.asset||other.token.label)===(f.token.asset||f.token.label))===i);
 const lead=usable.shift();
 while(results.length<2&&usable.length)results.push(usable.shift());
 const details=[];
 if(audience&&hasNumber(audience.values.followers))details.push([integer(audience.values.followers),'FOMO FOLLOWERS']);
 if(seasons?.values.busiest)details.push([integer(seasons.values.busiest.positions),'PEAK MONTH · CLOSES']);
 if(hasNumber(stats.publicCalls))details.push([integer(stats.publicCalls),'PUMP CALLS']);
 if(hasNumber(stats.tokens)&&stats.swaps)details.push([integer(stats.tokens),'TOKENS TRADED']);
 if(hasNumber(stats.fomoPositions))details.push([integer(stats.fomoPositions),'FOMO POSITIONS']);
 return {title,subtitle,lead,results,mutuals,details};
}

export function renderFinale(wrap,cards,state,h){
 const {id,text,integer,rule,tokenLogo,profileAvatar,engraving,paperGrain,th,esc}=h;
 const {ink,bg,gain,loss}=th,muted='#c7c2b8';
 const {title,subtitle,lead,results,mutuals,details}=featuredFacts(cards,wrap.stats,state,h);
 const cover=cards.find(c=>c.kind==='cover');
 const stats=wrap.sourceType==='fomo'?
  [[wrap.stats.positions,'POSITIONS'],[wrap.stats.tokens,'TOKENS']]:
  cover?.statsGrid?.length?cover.statsGrid.map(s=>[s.value,s.label.toUpperCase()]):
  [[wrap.stats.swaps,'TRADES'],[wrap.stats.activeDays,'ACTIVE DAYS']];
 const mono=(s,x,y,width,anchor='start',size=16,color=muted)=>text(s,x,y,size,color,{family:'Mono',anchor,width});
 const display=(s,x,y,size,width,color=ink,anchor='start')=>text(s,x,y,size,color,{display:true,width,anchor});
 const color=f=>f.sign===1?gain:f.sign===-1?loss:ink;
 const hasHandle=state.handle&&wrap.profile.handle;
 const handle=hasHandle?wrap.profile.handle:'ON RECORD';
 const header=display('TRENCHBOOK ’26',32,52,30,207)
  +(hasHandle&&wrap.profile.avatarUrl?profileAvatar({handle:handle.replace(/^@/,''),avatarUrl:wrap.profile.avatarUrl},365,43,32):'')
  +mono(handle,508,50,hasHandle&&wrap.profile.avatarUrl?126:245,'end',19,ink)+rule(72,.55);
 const hero=`<defs><clipPath id="${id}-hero"><rect x="13" y="72" width="514" height="368"/></clipPath><linearGradient id="${id}-shade"><stop stop-color="${bg}"/><stop offset=".58" stop-color="${bg}" stop-opacity=".78"/><stop offset="1" stop-color="${bg}" stop-opacity="0"/></linearGradient></defs>
 <g clip-path="url(#${id}-hero)">${engraving('/assets/art/core/oracle.png',204,80,368,452)}<rect x="178" y="72" width="166" height="368" fill="url(#${id}-shade)"/></g>`
  +title.map((s,i)=>text(s,31,i?264:179,i?101:115,ink,{display:true,width:i?328:280,condense:true,motion:'headline'})).join('')
  +text(subtitle,34,311,37,ink,{family:'Serif',width:277})+rule(344,.6,261)
  +stats.slice(0,2).map(([n,label],i)=>display(integer(n),i?155:33,397,59,102)
    +mono(label,i?157:35,421,i?126:105,'start',15)).join('')
  +`<path d="M13 440H527" stroke="${ink}" stroke-opacity=".65"/>`;

 function feature(item,y){
  const quote=item.detail;
  return `<g data-motion="row">`+mono(item.label,33,y+37,462)
   +tokenLogo(item.token,56,y+83,46)+display(item.token.label,91,y+103,57,202)
   +display(item.value,508,y+102,71,214,color(item),'end')
   +(quote?text(quote,33,y+145,29,ink,{family:'Serif',width:item.label==='MY PUMP CALL'?313:466}):'')
   +(item.label==='MY PUMP CALL'?mono('CALL TO PEAK',507,y+141,148,'end',15):'')+'</g>';
 }
 function pair(items,y){
  return items.map((item,i)=>{
   const x=i?290:33,w=items.length===1?460:218;
   return `<g data-motion="row">`+(i?`<path d="M270 ${y+22}v131" stroke="${ink}" stroke-opacity=".4"/>`:'')
    +mono(item.label,x,y+36,w)+tokenLogo(item.token,x+16,y+72,32)
    +display(item.token.label,x+43,y+85,37,w-43)
    +display(item.value,x,y+149,56,w,color(item))+'</g>';
  }).join('');
 }
 function extra(items,y){
  return items.map(([value,label],i)=>{
   const x=i?290:33,w=items.length===1?463:216;
   return mono(label,x,y+35,w)+display(value,x,y+96,60,w);
  }).join('');
 }
 let body='';
 if(lead&&results.length){
  body=feature(lead,440)+rule(607,.5)+pair(results,607);
 }else if(lead||results.length){
  body=lead?feature(lead,468):pair(results,462);
  if(details.length)body+=rule(661,.5)+extra(details.splice(0,2),661);
 }else{
  // A user may leave just the cover and recap selected.
  const rows=details.splice(0,2);
  body=display('2026',31,608,188,466)+rule(652,.55)
   +(rows.length?extra(rows,659):text('My year on record.',33,739,62,ink,{family:'Serif',width:465}));
 }
 body+=rule(781,.5);
 if(mutuals.length){
  const step=490/mutuals.length;
  body+=mono('FOMO MUTUALS',33,816,145)+`<path d="M181 810H508" stroke="${ink}" opacity=".26"/>`
   +mutuals.map((p,i)=>`<g data-motion="row">`+profileAvatar(p,52+step*i,862,40)
     +mono('@'+p.handle,80+step*i,868,step-55,'start',17,ink)+'</g>').join('');
 }else if(details.length)body+=extra(details.slice(0,2),781);
 else body+=text('Every trade tells a story.',270,858,42,ink,{family:'Serif',width:468,anchor:'middle'});
 const footer=rule(904,.55)+mono(wrap.period.label?.replace(/, 2026$/,'').toUpperCase()||'2026',33,932,285,'start',15)
  +mono('TRENCHBOOK.FUN',507,932,168,'end',16,ink);
 return `<svg xmlns="http://www.w3.org/2000/svg" class="story-card" viewBox="0 0 540 960" width="540" height="960" role="img" aria-labelledby="${id}-title">
 <title id="${id}-title">${esc(handle+' · '+title.join(' ')+' '+subtitle)}</title>
 <rect width="540" height="960" fill="${bg}"/>${paperGrain(id+'-grain',540,960)}
 <rect x="12" y="12" width="516" height="936" fill="none" stroke="${ink}" stroke-opacity=".66"/>${header}${hero}${body}${footer}</svg>`;
}
