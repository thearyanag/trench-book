import {tradePage} from './scrapbook-trades.js';
import {activityPage} from './scrapbook-activity.js';
import {historical,historyPage} from './scrapbook-history.js';
import {positiveInk,negativeInk,carbon,green,mark,paper,red,reveal,scrapbook,tilted} from './scrapbook.js';
import {cardHeadline} from './card-copy.js';
import {hasNumber} from './finale.js';

function mutuals(card,p){
 const {print,sticker,title,italic,variant}=p;
 const people=card.values.profiles.filter(person=>person.handle).slice(0,4);
 const n=people.length;
 // The graph can be partial. Count just the portraits printed on this page.
 const positions={
  1:[[112,298,324,380,-4]],
  2:[[49,284,223,283,-6],[270,465,212,285,5]],
  3:[[46,283,211,231,-5],[270,265,208,230,6],[154,544,228,234,-3]],
  4:[[55,265,200,228,-4],[286,262,196,225,4],[53,533,192,225,3],[273,528,208,238,-4]]
 };
 const headline=card.editorialHeadline||cardHeadline('reciprocal');
 const size=161/(.7+.86*(headline.length-1));
 let content=title(headline,79+size*.7,size,367)+mark('star',422,104,59,59,red,10*variant);
 if(!n)return content+italic('No portraits on record.',36,533,49,465);
 people.forEach((person,i)=>{
  const [x,y,w,h,deg]=positions[n][i];
  content+=print(person,x,y,w,h,deg+variant,i,'@'+person.handle.replace(/^@/,''));
 });
 if(n===3)content+=tilted(italic('gm',405,624,63,88),9,441,606)+mark('curl',392,661,85,70,paper,75,2)
  +mark('star',57,628,53,51,green,-13,1);
 if(n===1)content+=mark('curl',339,666,111,98,paper,10)+mark('rays',62,260,57,70,green,-5);
 if(n===2)content+=mark('crown',358,337,78,63,green,10)+mark('star',109,680,57,58,paper,-12);
 return content+sticker(n+(n===1?' MUTUAL':' MUTUALS'),45,813,241,60,green,-4)
  +italic('on Fomo.',305,858,50,186);
}

function receiptList(card,state,p,h){
 const loss=card.outcome==='loss';
 const {title,mono,line,display,scrap,tape,italic,variant,sticker}=p;
 const {money,pct,tokenLogo}=h;
 const rows=card.positions.slice(0,5);
 const headline=card.editorialHeadline||(loss?['THE','TUITION.']:['THE','WINNERS.']);
 const size=Math.min(124,179/(.7+.86*(headline.length-1)));
 const margin=headline.some(s=>s.length>6)?462:383;
 let body=title(headline,80+.7*size,size,margin);
 if(loss&&!card.factualCopy&&headline[0].length<=5)body+=tilted(italic('ouch.',318,145,44,112),-12,376,122)+mark('cross',438,85,49,54,red,9);
 const height=rows.length>=4?549:rows.length===3?511:440;
 const y=309+(549-height)*.24,step=(height-215)/Math.max(1,rows.length);
 const rowFont=Math.min(41,step*.52);
 const foot=y+height-64;
 const receipt=display('FOMO',69,y+47,42,205,carbon)
   +mono(loss?'2026  /  LOSSES':'2026  /  WINS',468,y+39,224,18,carbon,'end')+line(70,y+62,397,carbon)
   +mono('TOKEN',105,y+94,161,16,carbon)
   +(state.amounts?mono('P&L',337,y+94,95,15,carbon,'end'):'')
   +mono('FOMO RETURN',468,y+94,128,16,carbon,'end');
 // Keep the selected order (reported P&L). Percentage-only exports never
 // derive a return from a dollar figure or treat an unknown basis as zero.
 let lines='';
 rows.forEach((row,i)=>{
  const cy=y+109+step*(i+.5);
  const metric=hasNumber(row.returnRatio)?pct(row.returnRatio):'—';
  const logo=row.token?.logoUrl,indent=logo?151:106;
  lines+=reveal('row',
   mono(String(i+1).padStart(2,'0'),68,cy+6,33,16,carbon)
   +(logo?tokenLogo(row.token,122,cy,35,carbon):'')
   +display(row.token.label,indent,cy+rowFont*.35,rowFont,(state.amounts?246:310)-indent,carbon)
   +(state.amounts?mono(money(row.reportedPnl,true,true),337,cy+6,88,17,carbon,'end'):'')
   +display(metric,459,cy+rowFont*.35,rowFont,state.amounts?108:139,metric==='—'?carbon:loss?negativeInk:positiveInk,'end')
   +line(69,cy+step*.5,399,carbon,.43),i);
 });
 const bars=p.barcode(72,foot,168);
 body+=tilted(reveal('receipt',scrap(46,y,446,height,paper,5)+receipt+line(69,foot-19,399,carbon)+bars)
   +lines+tape(119,y-21,116,-8)+tape(324,y-19,116,10,1)
   +(rows.length&&hasNumber(rows[0].returnRatio)?mark('circle',state.amounts?343:315,y+109+step/2-26,state.amounts?137:165,55,loss?'#d82923':positiveInk,-1,5):''),
   3.3*variant,269,568);
 const stamp=card.factualCopy?rows.length+(rows.length===1?' POSITION':' POSITIONS'):loss?'PAID IN FULL.':'IN THE GREEN.';
 return body+sticker(stamp,178,807,307,70,loss?red:green,-5)+mark('star',35,829,45,47,red,-5,4);
}

function conviction(card,wrap,p,{tokenLogo,duration,eventDate}){
 const v=card.values;
 const {title,eye,italic,mono,display,scrap,variant}=p;
 const headline=card.editorialHeadline||cardHeadline('conviction');
 const size=Math.min(148,207/(.7+.86*(headline.length-1)));
 const status=v.still_open?['still','holding.']:['position','closed.'];
 const badge=tilted(reveal('stamp',scrap(133,593,342,81,green,7)
    +display(card.token.label,165,656,65,280,carbon)
    +`<circle cx="92" cy="631" r="48" fill="${paper}"/>`+tokenLogo(card.token,92,631,82,carbon)),-4,270,636);
 return title(headline,77+size*.7,size,356)
  +mark('star',430,84,58,61,red,12)
  +tilted(italic(status[0],405,193,39,96)+italic(status[1],381,229,43,121),-12,444,192)
  +eye(44,306,456,268,variant*4)
  +mark('curl',372,257,108,79,paper,97,1)
  +badge
  +display(duration(v.holding_seconds_in_period),270,809,159,476,paper,'middle')
  +mono('LONGEST HOLD',270,841,395,20,paper,'middle')
  +'<path data-motion="trace" pathLength="1" d="M60 859H480" stroke="#f3ebdb" stroke-width="2"/>'
  +'<circle cx="60" cy="859" r="4" fill="#f3ebdb"/><circle cx="480" cy="859" r="4" fill="#f3ebdb"/>'
  +mono(eventDate(v.episode_opened_at).toUpperCase(),42,886,166)
  +mono(v.still_open?eventDate(wrap.period.to).toUpperCase():'CLOSED',497,886,166,16,paper,'end');
}

function cover(card,wrap,state,p,h){
 const {bookRecap,integer,tokenLogo,money,duration,engraving}=h;
 const {display,mono,line,heading,sticker}=p;
 const rows=wrap.sourceType==='fomo'?[[card.values.positions,'POSITIONS CLOSED'],[card.values.tokens,'TOKENS TRADED']]:
  card.statsGrid?.length?card.statsGrid.map(item=>[item.value,item.label.toUpperCase()]):[[wrap.stats.swaps,'TRADES'],[wrap.stats.activeDays,'ACTIVE DAYS']];
 const stats=rows.filter(([v])=>hasNumber(v)).slice(0,bookRecap?2:3);
 const compact=bookRecap||stats.length>2;
 // Keep the arm behind the title and the face clear of the stats column.
 const art=engraving('/assets/art/core/liberty.png',224,74,337,bookRecap?600:821,{preserve:'none'});
 const fade=h.id+'-cover';
 let body=`<defs><linearGradient id="${fade}" x1="0%" x2="100%"><stop stop-color="#09090b"/><stop offset=".36" stop-color="#09090b" stop-opacity=".78"/><stop offset="1" stop-color="#09090b" stop-opacity="0"/></linearGradient>
   <clipPath id="${fade}-safe"><rect x="23" y="69" width="501" height="827"/></clipPath></defs>
   <g clip-path="url(#${fade}-safe)">${art}<rect x="208" y="68" width="153" height="826" fill="url(#${fade})"/></g>`
  +heading(card.editorialHeadline||cardHeadline('cover'),82,442,334,159)
  +sticker('CLASS OF ’26',42,453,224,61,red,-7)
  +mark('star',235,bookRecap?609:742,48,47,red,6);
 if(!bookRecap){
  const dates=wrap.period.label?.replace(/, 2026$/,'').toUpperCase();
  if(dates)body+=tilted(reveal('print',p.scrap(271,806,229,58,paper,5)
   +mono(dates,385,842,203,18,carbon,'middle'))+p.tape(321,792,96,3),-6,380,836);
 }
 stats.forEach(([n,label],i)=>{
  const y=(bookRecap?533:550)+i*(bookRecap?81:compact?112:153);
  const size=bookRecap?55:compact?80:100;
  body+=line(37,y,178)+display(integer(n),35,y+size*.8+5,size,184)
   +mono(label,37,y+size*.8+28,191,16);
 });
 if(bookRecap){
  const v=bookRecap.values;
  const stories=bookRecap.personalRecap?v.stories||[]:[v.highlight,v.toughest].filter(Boolean).map(row=>
   ({token:row.token,type:'money',value:row.reportedPnl,source:'Fomo · reported result'}));
  stories.slice(0,2).forEach((s,i)=>{
   const y=705+i*94,metric=s.type==='money'?money(s.value,state.amounts,true):
    s.type==='multiple'?Number(s.value).toFixed(2)+'×':s.type==='duration'?duration(s.value):integer(s.value)+' TRADES';
   body+=line(35,y,470)+tokenLogo(s.token,57,y+43,42)+display(s.token?.label||s.label,87,y+41,33,184)
    +display(metric,505,y+45,43,225,Number(s.value)<0?red:green,'end')+mono(s.source,86,y+70,414,13);
  });
 }
 return body;
}

function special(card,state,p,h){
 const {values:v,specialEdition:edition,token}=card;
 const {display,mono,italic,heading,sticker,variant}=p;
 const {money,pct,integer,tokenLogo,engraving,eventDate}=h;
 const lines=card.editorialHeadline||edition.headline;
 const dates=[...new Set([v.firstAt,v.lastAt].filter(Boolean).map(eventDate))].join(' – ');
 const counts=[['tradeCount','TRADE'],['closedPositionCount','CLOSED POSITION'],['openPositionCount','OPEN POSITION']]
  .filter(([key])=>hasNumber(v[key])).map(([key,noun])=>integer(v[key])+' '+noun+(Number(v[key])===1?'':'S')).join(' · ');
 const result=hasNumber(v.reportedPnl)&&(state.amounts||hasNumber(v.returnRatio));
 const amount=result?(state.amounts?money(v.reportedPnl,true,true):pct(v.returnRatio)):counts||'ON RECORD';
 const info=result?[state.amounts?'FOMO P&L':'FOMO RETURN',state.amounts&&hasNumber(v.returnRatio)?pct(v.returnRatio):'',v.resultAt?eventDate(v.resultAt):'']:[token.network,dates];
 const hasTicker=lines.join(' ').toUpperCase().includes(token.label.toUpperCase());
 const badge=tokenLogo(token,435,375,82,carbon);
 return heading(lines,128,298,473,110)
  +sticker('SPECIAL EDITION',42,76,206,42,red,-4)
  +engraving(edition.art,39,293,462,381)
  +tilted(reveal('stamp','<circle cx="435" cy="375" r="46" fill="#f3ebdb"/>'+badge),variant*6,435,375)
  +mark('star',52,545,63,66,red,12)
  +sticker(hasTicker?edition.editionTag:token.label,52,611,211,53,paper,-6)
  +display(amount,33,784,result?131:101,473,result&&Number(v.reportedPnl)<0?red:green)
  +mono(info.filter(Boolean).join(' · ').toUpperCase(),36,824,464,19)
  +italic(edition.caption,36,875,31,463);
}

export function renderScrapbookPage(card,wrap,state,h){
 const p=scrapbook(wrap,card.kind,h);
 let body;
 switch(card.kind){
  case 'cover':body=cover(card,wrap,state,p,h);break;
  case 'conviction':body=conviction(card,wrap,p,h);break;
  case 'fomo-top-five':body=receiptList(card,state,p,h);break;
  case 'reciprocal':case 'fomo-people':body=mutuals(card,p);break;
  case 'special-edition':body=special(card,state,p,h);break;
  case 'fomo-position':case 'fomo-thesis':case 'thesis':case 'best-call':
  case 'breakthrough':case 'small-position':case 'clean-exit':case 'drawdown':case 'ran-after':
   body=tradePage(card,wrap,state,p,h);break;
  default:body=historical(card.kind)?historyPage(card,wrap,state,p,h):activityPage(card,wrap,state,p,h);
 }
 const fomo=wrap.sourceType==='fomo'||card.kind.startsWith('fomo-')||['thesis','reciprocal'].includes(card.kind);
 const source=card.sourceLabel||(fomo?'FOMO':card.kind==='best-call'?'PUMP':'SOLANA');
 return p.page({who:state.handle?card.subjectHandle||wrap.profile.handle:'TRADER',source,title:card.title,body});
}
