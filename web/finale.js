import {scrapbook,tilted,reveal,mark,green,red,paper,carbon} from './scrapbook.js';
import {elapsed} from './scrapbook-history.js';
import {editionPersonality} from './edition-title.js';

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

function recapTitle(cards,stats,integer){
 const {title,card}=editionPersonality(cards,stats);
 let subtitle='My year in the trenches.';
 switch(title){
  case 'The Lifer':case 'The Believer':
   subtitle=`${Math.floor(card.values.holding_seconds_in_period/86400)} days in ${card.token.label}.`;
   break;
  case 'The Loyalist':subtitle=`${integer(card.values.active_days)} days trading ${card.token.label}.`;break;
  case 'The Regular':subtitle=`Back to ${card.token.label} for more.`;break;
  case 'The Caller':subtitle='My calls, on record.';break;
  case 'The Voice':subtitle='My thesis got a reaction.';break;
  case 'The Connector':subtitle='Familiar faces on Fomo.';break;
  case 'The Night Owl':subtitle='Most of my trades came at night.';break;
  case 'The Explorer':subtitle='Always another ticker to meet.';break;
  case 'The Comeback Kid':subtitle='Back to my high point.';break;
 }
 return {title:(title.toUpperCase()+'.').split(' '),subtitle};
}

function featuredFacts(cards,stats,options,{pct,integer,eventDate}){
 const find=kind=>cards.find(c=>c.kind===kind);
 const call=find('best-call'),social=find('fomo-people')||find('reciprocal');
 const mutuals=(social?.values.profiles||[]).filter(p=>p.handle).slice(0,3);
 const repeat=find('fomo-repeat')||find('fomo-returning')||find('returning');
 const soulmate=find('soulmate'),audience=find('fomo-audience'),seasons=find('fomo-seasons');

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
  if(card.kind==='before-graduation')add('BEFORE GRADUATION',card.token,elapsed(v.offsetSeconds));
  if(card.kind==='early-still-here')add('DAYS OPEN',card.token,integer(v.daysOpen));
  if(card.kind==='packed-house')add('WALLETS IN 1 MIN',card.token,integer(v.before.wallets));
  if(card.kind==='where-did-they-go')add('5 MIN · WALLETS',card.token,integer(v.before.wallets)+' → '+integer(v.after.wallets),'Same pool, 30 days apart.');
 }
 const usable=facts.filter((f,i)=>facts.findIndex(other=>(other.token.asset||other.token.label)===(f.token.asset||f.token.label))===i);
 const lead=usable.shift();
 while(results.length<2&&usable.length)results.push(usable.shift());
 const details=[];
 const collection=find('collection');
 if(collection)details.push([integer(collection.values.distinct),collection.values.source.toUpperCase()+' · SOLANA TOKENS']);
 if(audience&&hasNumber(audience.values.followers))details.push([integer(audience.values.followers),'FOMO FOLLOWERS']);
 if(seasons?.values.busiest)details.push([integer(seasons.values.busiest.positions),'PEAK MONTH · CLOSES']);
 if(hasNumber(stats.publicCalls))details.push([integer(stats.publicCalls),'PUMP CALLS']);
 if(!collection&&hasNumber(stats.tokens)&&stats.swaps)details.push([integer(stats.tokens),'TOKENS TRADED']);
 if(hasNumber(stats.fomoPositions))details.push([integer(stats.fomoPositions),'FOMO POSITIONS']);
 return {lead,results,mutuals,details};
}

export function renderFinale(wrap,cards,state,h){
 const {integer,tokenLogo}=h;
 const p=scrapbook(wrap,'summary',h);
 const {mono,display,italic,variant,print,line,scrap}=p;
 const {title,subtitle}=recapTitle(cards,wrap.stats,integer);
 const {lead,results,mutuals,details}=featuredFacts(cards,wrap.stats,state,h);
 const cover=cards.find(c=>c.kind==='cover');
 const stats=wrap.sourceType==='fomo'?
  [[wrap.stats.positions,'POSITIONS'],[wrap.stats.tokens,'TOKENS']]:
  cover?.statsGrid?.length?cover.statsGrid.map(s=>[s.value,s.label.toUpperCase()]):
  [[wrap.stats.swaps,'TRADES'],[wrap.stats.activeDays,'ACTIVE DAYS']];
 const named=state.handle&&wrap.profile.handle;
 const who=named||'TRADER';
 const portrait=named&&wrap.profile.avatarUrl?wrap.profile:null;
 const photo=portrait?print(portrait,303,99,194,244,variant*5,0,'CLASS OF ’26'):
  tilted(reveal('print',scrap(302,99,193,245,paper,3)
   +'<image href="/assets/art/core/oracle.png" x="309" y="106" width="179" height="230" preserveAspectRatio="xMidYMid slice"/>')
   +p.tape(340,83,113,7),variant*4,398,221);
 let body=photo+mark('star',443,342,48,48,red,-10)
  +p.heading(title,95,231,261,86)+italic(subtitle,35,273,37,255)+mark('underline',37,280,218,15,red,-4)
  +stats.slice(0,2).map(([n,label],i)=>display(integer(n),i?163:35,371,65,107)
   +mono(label,i?165:37,396,116,15)).join('');

 function feature(item){
  const call=item.label==='MY PUMP CALL';
  return tilted(reveal('receipt',scrap(34,427,472,144,green,6)
   +mono(item.label,52,456,242,16,carbon)
   +tokenLogo(item.token,75,494,43,carbon)
   +display(item.token.label,108,515,57,147,carbon)
   +display(item.value,487,512,84,224,carbon,'end')
   +(item.detail?italic(item.detail,51,550,27,call?290:420,carbon):'')
   +(call?mono('CALL TO PEAK',487,548,139,15,carbon,'end'):'')
  ),variant*1.7,270,500);
 }

 function pair(items,y){
  return items.map((item,i)=>{
   const x=i?291:35,w=items.length===1?465:213;
   return reveal('row',(i?`<path d="M270 ${y+3}v134" stroke="${paper}" stroke-opacity=".45"/>`:'')
    +mono(item.label,x,y+17,w)
    +tokenLogo(item.token,x+17,y+56,33)
    +display(item.token.label,x+44,y+69,37,w-44)
    +display(item.value,x,y+134,62,w,item.sign>0?green:item.sign<0?red:paper),i);
  }).join('');
 }

 function extra(items,y){
  return items.map(([value,label],i)=>{
   const x=i?291:35,w=items.length===1?462:214;
   return mono(label,x,y+36,w)+display(value,x,y+100,63,w);
  }).join('');
 }

 if(lead&&results.length){
  body+=feature(lead)+pair(results,595);
 }else if(lead||results.length){
  body+=lead?feature(lead):pair(results,426);
  if(details.length)body+=line(35,604,470)+extra(details.splice(0,2),614);
  else body+=italic('My year on record.',270,694,52,470,paper,'middle');
 }else{
  // Cover-only edits still have aggregate activity, but no trade to feature.
  const rows=details.splice(0,2);
  body+=display('2026',34,578,191,470)+line(35,614,470)
   +(rows.length?extra(rows,617):italic('My year on record.',35,701,59,461));
 }
 body+=line(35,755,470);
 if(mutuals.length){
  const step=480/mutuals.length;
  body+=mono('FOMO MUTUALS',35,786,248)
   +mutuals.map((person,i)=>{
    const x=36+step*i;
    return reveal('row',tilted(scrap(x,808,48,52,paper,1.5)+p.picture(person,x+3,811,42,46),
     i%2?6:-5,x+24,834)+mono('@'+person.handle,x+56,842,step-61,16),i+2);
   }).join('');
 }else if(details.length)body+=extra(details.slice(0,2),762);
 else body+=italic('Every trade tells a story.',270,846,43,470,paper,'middle');
 const source=wrap.period.label?.replace(/, 2026$/,'')||'2026';
 return p.page({who,source,title:who+' · '+title.join(' ')+' '+subtitle,body});
}
