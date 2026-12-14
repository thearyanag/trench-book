import {cardHeadline} from './card-copy.js';
import {hasNumber} from './finale.js';
import {carbon,green,mark,negativeInk,paper,positiveInk,red,reveal,tilted} from './scrapbook.js';

function audience(card,wrap,state,p,h){
 const v=card.values,person=state.handle?wrap.profile:null;
 const {integer,eventDate}=h;
 const {heading,print,mono,display,sticker,stats,variant}=p;
 const badge=v.rank?[[`TOP ${integer(v.rank)}`,'ALL-TIME FOMO BADGE',green]]:[];
 const facts=[...badge,[v.following==null?'—':integer(v.following),'FOLLOWING']];
 return heading(card.editorialHeadline||['WATCHING','THE TAPE.'],88,311,455,123)
  +print(person,52,358,201,248,variant*6,0,person?.handle||'TRADER')
  +mark(v.rank?'crown':'star',351,346,79,69,red,variant*10)
  +mark('curl',317,478,143,88,paper,44)
  +sticker('FOMO',290,428,192,67,green,-6)
  +display(integer(v.followers),33,724,130,466)
  +mono('FOLLOWERS',37,753,179,18)+mono(eventDate(v.observedAt).toUpperCase(),505,753,200,17,paper,'end')
  +p.line(35,772,469)+stats(facts,785);
}

function repeat(card,p,h){
 const v=card.values,fomo=card.kind!=='returning',episodes=(fomo?v.episodes:card.cycles)||[];
 const cycles=episodes.slice(-3);
 const {heading,display,mono,line,ticket,variant}=p;
 const {integer,duration,eventDate,tokenLogo}=h;
 const rows=cycles.map((c,i)=>{
  const y=580+(i+.5)*207/cycles.length;
  const held=!fomo&&c.holdingSeconds!=null;
  return reveal('row',mono('0'+(i+1),69,y+6,56,18,carbon)
   +mono(c.openedAt?eventDate(c.openedAt).toUpperCase():fomo?'—':'HELD EARLIER',172,held?y-3:y+7,153,19,carbon)
   +(held?mono('HELD '+duration(c.holdingSeconds).toUpperCase(),172,y+19,150,14,carbon):'')
   +mono(eventDate(c.closedAt).toUpperCase(),471,y+7,133,19,carbon,'end')+line(68,y+103/cycles.length-1,404,carbon,.4),i);
 }).join('');
 const docket=mono('RECENT',68,562,85,15,carbon)+mono('OPENED',172,562,135,15,carbon)
  +mono('CLOSED',471,562,129,15,carbon,'end')+line(68,578,404,carbon)+rows;
 return heading(card.editorialHeadline||cardHeadline('returning'),85,285,461,130)
  +tokenLogo(card.token,92,388,106)+display(card.token.label,169,414,86,332)
  +mark('underline',173,428,250,16,red,-4)+mark('rays',93,283,53,47,green)
  +ticket(docket,44,522,448,295,variant*3)
  +tilted(reveal('stamp',p.scrap(54,462,389,65,green,5)
    +display(integer(fomo?v.count:v.full_exit_cycles),70,515,56,96,carbon)
    +display(fomo?'CLOSED POSITIONS':'COMPLETE EXITS',172,510,38,257,carbon)),variant*-3,249,495)
  +p.italic(fomo?'Couldn’t stay away.':'Full exits on record.',270,873,40,446,paper,'middle');
}

function bar(x,y,w,height,color,order){
 return `<rect data-motion="bar" data-axis="y" data-order="${order}" x="${x}" y="${y-height}" width="${w}" height="${height}" fill="${color}"/>`;
}

function seasons(card,p,h){
 const {positions,months,busiest}=card.values;
 const year=busiest.month.slice(0,4),same=months.every(m=>m.month.startsWith(year+'-'));
 const totals=new Map(months.map(m=>[m.month,m.positions]));
 const labels=same?Array.from({length:12},(_,i)=>year+'-'+String(i+1).padStart(2,'0')):months.map(m=>m.month);
 const name=(s,style)=>new Date(s+'-15T12:00:00Z').toLocaleDateString('en-US',{month:style,timeZone:'UTC'}).toUpperCase();
 const month=name(busiest.month,'long')+(same?'':' '+year);
 const active=months.filter(m=>m.positions>0).length;
 const count=positions??months.reduce((total,m)=>total+m.positions,0);
 const {mono,heading,display,variant,graphPaper,tape}=p;
 const step=408/labels.length;
 let chart=graphPaper(44,445,450,316)+mono('CLOSED POSITIONS'+(same?'  /  '+year:''),65,480,287,16,carbon)
  +p.line(65,708,409,carbon);
 labels.forEach((label,i)=>{
  const n=totals.get(label)||0,cx=65+step*(i+.5),peak=label===busiest.month;
  const height=n?Math.max(4,175*n/Math.max(1,busiest.positions)):1;
  chart+=bar(cx-step*.32,708,step*.64,height,peak?positiveInk:carbon,i);
  if(peak)chart+=mono(h.integer(n),cx,697-height,74,17,carbon,'middle');
  if(i%Math.ceil(labels.length/12)===0)chart+=mono(name(label,'short'),cx,735,step,13,carbon,'middle');
 });
 return heading(card.editorialHeadline||['MORE THAN','ONE ERA.'],86,274,467)
  +p.stats([[month,'PEAK CLOSING MONTH',green],[h.integer(busiest.positions),'POSITIONS']],312)
  +tilted(chart+tape(311,426,132,6)+tape(45,742,105,14,1),variant*2,269,603)
  +p.sticker(active+' ACTIVE MONTH'+(active===1?'':'S'),39,802,242,64,paper,-4)
  +mono(h.pct(busiest.positions/Math.max(1,count),false)+' CLOSED',304,829,205,18)
  +mono('IN '+month,304,854,201,18);
}

function soulmate(card,p,h){
 const {tradeDays,token,values:v}=card;
 const days=tradeDays?.days||[];
 const selected=days.length<=5?days:Array.from({length:5},(_,i)=>days[Math.round(i*(days.length-1)/4)]);
 const {heading,mono,display,variant}=p;
 let chart=p.graphPaper(44,427,451,276)+mono('BUY',74,469,69,16,positiveInk)+mono('SELL',143,469,69,16,negativeInk)
  +mono(selected.length<days.length?'5 OF '+days.length+' DAYS':'TRADING DAYS',470,469,241,15,carbon,'end');
 const max=Math.max(1,...selected.flatMap(d=>[d.buys,d.sells]));
 const countMode=selected.some(d=>d.sides.length>4);
 let order=0;
 selected.forEach((day,i)=>{
  const cx=65+406*(i+.5)/selected.length;
  const sides=countMode?[['buy',day.buys],['sell',day.sells]].filter(([,n])=>n):day.sides.map(s=>[s,1]);
  sides.forEach(([side,n],j)=>{
   const x=cx+(j-(sides.length-1)/2)*(countMode?28:16),height=countMode?Math.max(5,93*n/max):87;
   chart+=bar(x-6,625,13,height,side==='buy'?positiveInk:negativeInk,order++);
   if(countMode)chart+=mono(n,x,618-height,26,15,carbon,'middle');
  });
  chart+=mono(day.date.slice(5).replace('-','/'),cx,657,78,17,carbon,'middle');
 });
 return heading(card.editorialHeadline||cardHeadline('soulmate',{token:token.label}),80,285,460,117)
  +h.tokenLogo(token,84,354,86)+display(token.label,150,386,86,342)
  +tilted(chart+p.tape(226,410,110,4),variant*3,270,565)
  +p.stats([[h.integer(v.swap_transactions),'TRADES',green],[h.integer(v.active_days),'TRADING DAYS']],745)
  +mark('underline',40,858,200,14,red,-4);
}

function tokenList(card,p,h){
 const rows=card.tokens.slice(0,5);
 const ledger=p.mono('TOKEN',112,352,171,16,carbon)+p.mono('TRADES',462,352,143,16,carbon,'end')+p.line(67,366,403,carbon)
  +rows.map((token,i)=>{
   const y=416+i*81;
   return reveal('row',p.mono('0'+(i+1),70,y+5,34,17,carbon)+h.tokenLogo(token,129,y,41,carbon)
     +p.display(token.label,163,y+2,34,189,carbon)+p.mono(token.active_days+' ACTIVE DAYS',163,y+24,198,14,carbon)
     +p.display(h.integer(token.swap_transactions),465,y+13,41,94,carbon,'end')+p.line(67,y+39,403,carbon,.32),i);
  }).join('');
 return p.heading(card.editorialHeadline||cardHeadline('top-five'),79,273,470)
  +p.ticket(ledger,44,304,448,503,3*p.variant)
  +p.sticker('RANKED BY ACTIVE DAYS',66,806,396,65,green,-4);
}

function firstTrade(card,wrap,p,h){
 const {openingTrade:trade,values:v,token}=card;
 const zone=wrap.period.timezone||'UTC';
 const time=new Intl.DateTimeFormat('en-US',{hour:'numeric',minute:'2-digit',timeZone:zone}).format(new Date(v.at));
 const facts=[[time,zone.split('/').at(-1).replaceAll('_',' ').toUpperCase()]];
 if(trade)facts.unshift([Number(trade.quantity).toLocaleString('en-US',{notation:'compact',maximumSignificantDigits:4}),'TOKENS '+(trade.side==='buy'?'BOUGHT':'SOLD'),green]);
 return p.heading(card.editorialHeadline||cardHeadline('opening-trade',{token:token.label}),83,327,460)
  +p.ticket(p.mono('FIRST TRADE   /   SOLANA',71,440,351,18,carbon)+p.line(70,460,402,carbon)
   +p.display(h.eventDate(v.at).toUpperCase(),69,575,118,390,carbon)+p.barcode(71,620,386),47,386,444,296,-4)
  +h.tokenLogo(token,436,391,94,paper)+mark('circle',370,325,133,132,red,9)
  +p.stats(facts,755);
}

function eras(card,p,h){
 const eras=card.eras;
 const space=561/Math.max(1,eras.length);
 return p.heading(card.editorialHeadline||cardHeadline('eras'),84,266,462)
  +eras.map((era,i)=>{
   const y=308+i*space,height=space-33,token=era.tokens[0];
   const text=p.mono(h.eventDate(era.from)+' – '+h.eventDate(era.to),70,y+34,379,17,carbon)
    +h.tokenLogo(token,95,y+height*.52,53,carbon)
    +p.display(token?.label||'A NEW CHAPTER',144,y+height*.52+17,52,320,carbon)
    +p.mono(h.integer(era.swap_transactions)+' TRADES',73,y+height-23,364,18,carbon);
   return p.ticket(text,46,y,448,height,i%2?-2:2,i%2?green:paper);
  }).join('');
}

function rhythm(card,wrap,state,p,h){
 const {values:v,kind}=card;
 const zone=state.timezone||wrap.period.timezone||'UTC';
 const data=kind==='hours'?h.hoursFor(wrap,zone):null;
 const character=kind==='character';
 const words=character?String(v.character).split(' '):[];
 const copy=character?(words.length>1?[words.slice(0,-1).join(' '),words.at(-1)+'.']:[v.character+'.']):
  cardHeadline(kind,{hour:data?.hour,day:v.day?h.eventDate(v.day+'T12:00:00Z'):''});
 const title=p.heading(card.editorialHeadline||copy,85,312,463);
 const values=data?data.counts:kind==='changed'?[v.early_swap_transactions,v.late_swap_transactions]:
  (wrap.activityWeeks||[]).map(row=>row.trades);
 const caption=data?'TRADES BY HOUR':kind==='changed'?'TRADES BY PERIOD':'TRADES BY WEEK';
 let chart=p.graphPaper(44,386,450,283)+p.mono(caption,68,428,362,19,carbon)+p.line(66,612,403,carbon);
 const max=Math.max(1,...values),step=400/Math.max(1,values.length);
 values.forEach((n,i)=>{
  const height=n?Math.max(3,n/max*135):1;
  const width=Math.min(88,step*.68),x=68+step*(i+.5);
  chart+=bar(x-width/2,612,width,height,n===max?positiveInk:carbon,i);
  if(data&&i%6===0)chart+=p.mono(String(i).padStart(2,'0'),x,642,32,16,carbon,'middle');
  if(kind==='changed')chart+=p.mono(i?'LATER':'EARLIER',x,641,173,16,carbon,'middle')
    +p.mono(h.integer(n),x,600-height,170,17,carbon,'middle');
 });
 if(!data&&kind!=='changed'&&values.length)chart+=p.mono(h.eventDate(wrap.activityWeeks[0].date+'T12:00:00Z'),66,642,167,16,carbon)
  +p.mono(h.eventDate(wrap.activityWeeks.at(-1).date+'T12:00:00Z'),466,642,164,16,carbon,'end');
 let highlights;
 if(data)highlights=[[h.integer(data.count),'TRADES AT PEAK',green],[data.hour,zone.split('/').at(-1).replaceAll('_',' ').toUpperCase()]];
 if(character){
  const labels={repeat_exit_cycles:'COMPLETE EXITS',active_days:'ACTIVE DAYS',distinct_non_quote_tokens:'TOKENS',median_holding_seconds:'TYPICAL HOLD',supported_holding_episodes:'HOLDING PERIODS'};
  highlights=v.facts.flatMap(f=>Object.entries(f)).filter(([,n])=>hasNumber(n)).slice(0,2)
   .map(([key,n])=>[key.endsWith('_seconds')?h.duration(n):h.integer(n),labels[key]||'TRADES']);
 }
 if(kind==='unusual-day')highlights=[[h.integer(v.swap_transactions),'TRADES THAT DAY',green],Number(v.median_daily_transactions)>0?[v.median_daily_transactions,'TRADES ON A TYPICAL DAY']:[wrap.stats.activeDays,'DAYS TRADED']];
 if(kind==='changed')highlights=[[h.pct(Math.abs(v.frequency_change),false),(v.frequency_change>0?'MORE':'FEWER')+' TRADES IN THE LATER PERIOD',green]];
 return title+tilted(chart+p.tape(195,368,134,-7),p.variant*3,270,530)
  +mark('star',425,322,61,60,red,13)+p.stats(highlights,741);
}

export function activityPage(card,wrap,state,p,h){
 switch(card.kind){
  case 'fomo-audience':return audience(card,wrap,state,p,h);
  case 'fomo-repeat':case 'fomo-returning':case 'returning':return repeat(card,p,h);
  case 'fomo-seasons':return seasons(card,p,h);
  case 'soulmate':return soulmate(card,p,h);
  case 'top-five':return tokenList(card,p,h);
  case 'opening-trade':return firstTrade(card,wrap,p,h);
  case 'eras':return eras(card,p,h);
  case 'character':case 'hours':case 'changed':case 'unusual-day':return rhythm(card,wrap,state,p,h);
  default:return p.heading(card.editorialHeadline||[card.title],108,325,465);
 }
}
