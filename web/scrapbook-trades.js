import {cardHeadline} from './card-copy.js';
import {hasNumber,shareQuote,walletReturn} from './finale.js';
import {carbon,green,mark,negativeInk,paper,positiveInk,red,reveal,tilted} from './scrapbook.js';

function quoteLines(quote,width,fitted){
 // Fit editorial quotes using the actual typeface. Limit unusually long posts
 // at a word boundary and make the omission visible.
 const lines=[];
 let line='';
 for(const word of quote.split(/\s+/)){
  const next=line?line+' '+word:word;
  if(line&&fitted(next,37,width,'Serif',400)<37){lines.push(line);line=word}
  else line=next;
 }
 if(line)lines.push(line);
 if(lines.length>6)return [...lines.slice(0,5),lines[5]+'…”'];
 return lines;
}

function tokenStrip(token,x,y,w,angle,p,h,color=green){
 const {scrap,display}=p;
 return tilted(reveal('stamp',scrap(x,y,w,70,color,5)+h.tokenLogo(token,x+39,y+35,48,carbon)
  +display(token.label,x+76,y+53,51,w-93,carbon)),angle,x+w/2,y+35);
}

function resultText(v,h){
 if(hasNumber(v.returnRatio))return h.pct(v.returnRatio);
 return Number(v.reportedPnl)>0?'GAIN':Number(v.reportedPnl)<0?'LOSS':'ON RECORD';
}

function thesis(card,wrap,state,p,h){
 const {values:v,token}=card;
 const call=card.kind==='best-call';
 const {display,mono,italic,line,heading,ticket,variant}=p;
 const {fitted,engraving,eventDate,money,pct,price,thesisHeadline,tokenLogo}=h;
 const headline=thesisHeadline(card.editorialHeadline);
 const quote=shareQuote(v.quote,state);
 const short=call&&quote.length<72;
 const width=short?262:444;
 const lines=quoteLines(quote?'“'+quote+'”':'On the record.',width-46,fitted);
 const step=Math.min(45,190/Math.max(1,lines.length));
 const start=short?323:291;
 const height=short?Math.max(163,89+lines.length*step):330;
 const date=eventDate(v.at).toUpperCase();
 let copy;
 if(short){
  copy=mono(date+'   /   PUMP',64,start+37,width-41,16,carbon)+line(64,start+53,width-43,carbon);
 }else{
  const person=state.handle?wrap.profile:null;
  copy=p.picture(person,68,start+22,58,58)
   +display(person?.handle||'TRADER',142,start+61,33,218,carbon)
   +mono(date,454,start+55,88,17,carbon,'end')+line(68,start+99,395,carbon);
 }
 const y=short?start+90:start+212-(lines.length-1)*step/2;
 copy+=lines.map((s,i)=>italic(s,67,y+i*step,step*.92,width-48,carbon)).join('');
 const top=heading(headline,89,short?230:254,471,short?136:123);
 let body=short?engraving('/assets/art/core/oracle.png',187,208,359,445)
   +mark('star',57,246,49,50,red,-10)+mark('underline',38,212,400,14,red,-2)
   +mark('curl',59,534,126,53,red,7):'';
 body+=top+ticket(copy,45,start,width,height,short?-6:variant*3.6)
   +mark('underline',69,y+(lines.length-1)*step+8,short?89:164,13,red,short?-6:variant*3.6);
 if(short)body+=tokenStrip(token,42,603,Math.min(421,Math.max(182,95+token.label.length*25)),-4,p,h);
 else body+=tokenLogo(token,64,682,58)+display(token.label,111,701,58,380);
 const metric=call?Number(v.peak).toFixed(2)+'×':resultText(v,h);
 const color=call||Number(v.reportedPnl)>=0?green:red;
 const end=call?v.peakAt:card.storyPosition?.closedAt;
 const label=call?'FROM CALL TO PEAK':hasNumber(v.returnRatio)?'RETURN ON FOMO':'REALIZED P&L · FOMO';
 body+=display(metric,31,call&&short?801:813,call&&short?151:124,472,color)
   +mono(label,35,850,302,20);
 if(end)body+=mono((call?'PEAK ':'CLOSED ')+eventDate(end).toUpperCase(),505,849,163,16,paper,'end');
 if(state.amounts){
  const entries=call?[['AT CALL',v.price],['AT PEAK',v.peakPrice]]:[['AVG ENTRY',v.entryPrice],['AVG EXIT',v.exitPrice]];
  const details=entries.filter(([,n])=>hasNumber(n)).map(([name,value])=>name+' '+price(value));
  const pnl=!call&&hasNumber(v.reportedPnl);
  if(pnl)body+=mono('P&L',36,883,40,16)+mono(money(v.reportedPnl,true,true),78,883,144,16,color);
  if(details.length)body+=mono(details.join('  ·  '),pnl?231:36,883,pnl?273:466,16);
 }
 return body;
}

function walletTicket(card,state,p,h){
 const {values:v,token}=card;
 const {display,mono,heading,ticket,line,barcode,variant}=p;
 const {money,pct,eventDate,tokenLogo,engraving}=h;
 const ratio=walletReturn(card);
 const gain=v.realized_pnl_usd_gross;
 const metric=hasNumber(ratio)?pct(ratio):state.amounts?money(gain,true,true):Number(gain)>0?'IN PROFIT':'ON RECORD';
 const date=card.receipts?.find(row=>row.at)?.at;
 const details=state.amounts&&hasNumber(ratio)?'ENTRY '+money(card.entrySpend)+'   /   GAIN '+money(gain,true,true):
  hasNumber(ratio)?'AS A % OF ENTRY SPEND':'SUPPORTED SALES';
 const stub=mono((date?eventDate(date).toUpperCase()+'  /  ':'')+'SOLANA',64,533,250,17,carbon)
  +mono('No. '+String(h.index+1).padStart(2,'0'),468,533,100,17,carbon,'end')+line(64,547,405,carbon)
  +tokenLogo(token,91,589,50,carbon)+display(token.label,133,608,52,185,carbon)
  +mono('WALLET TRADE',467,595,138,16,carbon,'end')
  +display(metric,62,722,127,412,carbon)
  +mono('REALIZED GAIN  /  BEFORE FEES',65,761,407,19,carbon)
  +mono(details,65,789,407,16,carbon)+barcode(65,811,402);
 const headline=card.editorialHeadline||(card.kind==='breakthrough'?['THE','TRADE','THAT','PAID.']:cardHeadline(card.kind));
 return engraving('/assets/art/core/winged-nike.png',171,121,406,434)
  +heading(headline,85,444,286,116)+mark('underline',36,452,212,16,red,-4)
  +mark('star',419,99,62,60,red,12)
  +ticket(stub,41,497,453,365,variant*4.2,green)
  +tilted(mark('circle',319,567,164,49,negativeInk,-4,2),variant*4.2,267,679);
}

function exitChart(card,state,p,h){
 const {values:v,token,kind}=card;
 const {display,mono,heading,graphPaper,tape,variant}=p;
 const {pct,price,tokenLogo,engraving}=h;
 const clean=kind==='clean-exit',drop=kind==='drawdown';
 const relative=Number(v.exit_to_subsequent_high);
 const metric=clean?(relative>1?relative.toFixed(2)+'×':pct(relative,false)):
  drop?'−'+pct(Math.abs(v.post_exit_decline),false):pct(v.hypothetical_price_change);
 const label=clean?(relative>1?'':'OF ')+'THE NEXT DAY’S HIGH':
  drop?'PRICE DROP AFTER YOU SOLD':'PRICE RISE AFTER YOU SOLD';
 const headline=card.editorialHeadline||cardHeadline(kind);
 const points=card.chart?.points||[];
 let chart=graphPaper(43,437,454,252)
  +tokenLogo(token,82,469,38,carbon)+display(token.label,114,484,40,198,carbon)
  +mono('AFTER MY EXIT',476,474,162,16,carbon,'end');
 if(points.length>1){
  const first=points[0],last=points.at(-1),values=points.map(row=>row.value);
  const low=Math.min(...values,Number(v.window?.low??Infinity)),high=Math.max(...values,Number(v.window?.high??-Infinity));
  const coords=points.map(row=>[67+(row.time-first.time)*403/Math.max(1,last.time-first.time),
   640-(row.value-low)*126/(high-low||1)]);
  for(let i=1;i<points.length;i++){
   const color=points[i].value>=points[i-1].value?positiveInk:negativeInk;
   chart+=`<path data-motion="trace" data-step="${i-1}" data-steps="${points.length-1}" pathLength="1" d="M${coords[i-1].join(' ')} L${coords[i].join(' ')}" stroke="${color}" fill="none" stroke-width="4" stroke-linecap="round"/>`;
  }
  chart+=`<circle data-motion="dot" data-at="start" cx="67" cy="${coords[0][1]}" r="7" fill="${negativeInk}"/>
    <circle data-motion="dot" data-at="end" cx="470" cy="${coords.at(-1)[1]}" r="6" fill="${carbon}"/>`
   +mono('SOLD'+(state.amounts?' '+price(first.value):''),62,671,194,16,carbon)
   +mono('LATER'+(state.amounts?' '+price(last.value):''),478,671,202,16,carbon,'end')
   +mark('circle',50,coords[0][1]-14,36,28,negativeInk,6,6);
 }else chart+=p.italic('See the sale in your receipts.',270,586,36,391,carbon,'middle');
 const art=clean?'winged-nike':drop?'columns':'icarus';
 return engraving('/assets/art/core/'+art+'.png',203,132,343,353)
  +heading(headline,93,369,302,115)+mark('underline',34,377,237,13,red,-5)
  +tilted(chart+tape(151,419,121,-8)+tape(360,421,104,15,1),variant*3,270,563)
  +display(metric,31,815,130,475,drop?red:green)
  +mono(label,35,866,469,20);
}

function position(card,state,p,h){
 const {token,values:v}=card;
 const {display,mono,heading,line,ticket,variant}=p;
 const {money,pct,eventDate,price,engraving}=h;
 const loss=Number(v.reportedPnl)<0;
 const headline=card.editorialHeadline||(loss?['PAID THE','TUITION.']:['THIS ONE','PRINTED.']);
 const metric=resultText(v,h),color=loss?red:green;
 const dates=(label,value,x,anchor)=>mono(label,x,684,188,16,carbon,anchor)
  +display(eventDate(value).toUpperCase(),x,756,65,191,carbon,anchor);
 let details=mono('FOMO  /  '+(token.network||'SPOT').toUpperCase(),68,627,219,17,carbon)
  +mono('CLOSED POSITION',468,627,173,17,carbon,'end')+line(67,645,403,carbon)
  +dates('OPENED',v.openedAt,67,'start')+dates('CLOSED',v.closedAt,470,'end')
  +line(67,780,403,carbon);
 if(state.amounts){
  const values=[['BASIS',v.basis,money],['AVG ENTRY',v.entryPrice,price],['AVG EXIT',v.exitPrice,price]]
   .filter(([,val])=>hasNumber(val)).map(([key,val,format])=>key+' '+format(val));
  details+=mono(values.join(' · ')||'FOMO POSITION',68,822,400,16,carbon);
 }else{
  details+=p.barcode(68,798,161)+mono('ON RECORD',469,822,213,17,carbon,'end');
 }
 const art=loss?'icarus':'atlas';
 return engraving('/assets/art/core/'+art+'.png',275,81,245,308)
  +heading(headline,91,303,289,114)
  +tokenStrip(token,40,331,Math.min(405,Math.max(216,104+token.label.length*26)),-3,p,h,loss?red:green)
  +display(metric,31,520,131,475,color)
  +mono(hasNumber(v.returnRatio)?'FOMO RETURN':'REALIZED P&L · FOMO',34,558,238,18)
  +(state.amounts?mono(money(v.reportedPnl,true,true)+' P&L',506,558,221,17,color,'end'):'')
  +ticket(details,44,588,451,266,variant*3)
  +mark(loss?'cross':'tick',440,827,56,52,color,-9);
}

export function tradePage(card,wrap,state,p,h){
 switch(card.kind){
  case 'thesis':case 'fomo-thesis':case 'best-call':return thesis(card,wrap,state,p,h);
  case 'breakthrough':case 'small-position':return walletTicket(card,state,p,h);
  case 'fomo-position':return position(card,state,p,h);
  case 'clean-exit':case 'ran-after':case 'drawdown':return exitChart(card,state,p,h);
 }
}
