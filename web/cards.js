import {cardHeadline} from './card-copy.js';
import {describeFomoCard,fomoContent} from './fomo-cards.js';

const obsidian={bg:'#09090B',ink:'#F2EFE9',soft:'#9A968E',gain:'#00E878',loss:'#FF5252',panel:'#141418',tableBg:'#141418',tableInk:'#F2EFE9',accent:'#00E878'};
const bone={bg:'#F2EFE9',ink:'#09090B',soft:'#5B5750',gain:'#007A40',loss:'#C81E1E',panel:'#E7E2D8',tableBg:'#FFFFFF',tableInk:'#09090B',accent:'#09090B'};
const vermilion={bg:'#E52E2A',ink:'#09090B',soft:'#2B0707',gain:'#064E29',loss:'#C81E1E',panel:'#F2EFE9',tableBg:'#F2EFE9',tableInk:'#09090B',accent:'#09090B'};
export const THEMES={obsidian,bone,vermilion,plum:obsidian,lilac:bone,citron:obsidian};
const darkKinds=new Set(['cover','thesis','fomo-thesis','best-call','conviction','ran-after','fomo-seasons','fomo-audience','summary']);
const paperKinds=new Set(['drawdown','clean-exit','soulmate','top-five','fomo-top-five','fomo-position','returning','fomo-repeat','fomo-returning','hours','unusual-day','opening-trade','changed','reciprocal','fomo-people','character','eras']);
export function surfaceFor(card){
 if(card.specialEdition)return THEMES[card.specialEdition.surface]||obsidian;
 if(card.kind==='fomo-top-five'&&card.outcome==='loss'||card.kind==='fomo-position'&&Number(card.values?.reportedPnl)<0)return vermilion;
 if(darkKinds.has(card.kind))return obsidian;
 if(paperKinds.has(card.kind))return bone;
 return THEMES[card.theme]||obsidian;
}
export function engraving(href,x,y,width,height,opts=1){
 const {opacity=1,preserve='xMidYMid meet',clip=null}=typeof opts==='number'?{opacity:opts}:opts;
 const art=`<image data-motion="art" aria-hidden="true" href="${esc(href)}" x="${x}" y="${y}" width="${width}" height="${height}" opacity="${opacity}" preserveAspectRatio="${esc(preserve)}"/>`;
 return clip?`<g clip-path="url(#${esc(clip)})">${art}</g>`:art;
}
export const paperGrain=(id,width,height)=>`<defs><filter id="${id}"><feTurbulence type="fractalNoise" baseFrequency=".78" numOctaves="3" stitchTiles="stitch"/></filter></defs><rect width="${width}" height="${height}" filter="url(#${id})" opacity=".035" pointer-events="none"/>`;
export const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const num=value=>Number(value??0);
export const money=(value,visible=true,signed=false)=>{
  if(!visible)return '•••';if(value==null||!Number.isFinite(Number(value)))return '—';
  const n=Number(value);return (n<0?'−':signed&&n>0?'+':'')+'$'+Math.abs(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
};
export function price(value,visible=true){
  if(!visible)return '•••';if(value==null)return '—';const n=Number(value);if(!Number.isFinite(n))return '—';
  if(n>=1)return '$'+n.toLocaleString('en-US',{maximumFractionDigits:2,minimumFractionDigits:2});
  if(!n)return '$0';return '$'+n.toFixed(Math.min(12,Math.max(4,Math.ceil(-Math.log10(n))+3))).replace(/0+$/,'');
}
export const pct=(value,signed=true)=>{const n=Number(value)*100;return(n<0?'−':signed&&n>0?'+':'')+Math.abs(n).toLocaleString('en-US',{minimumFractionDigits:1,maximumFractionDigits:1})+'%'};
export function duration(seconds){const d=Math.floor(seconds/86400),h=Math.floor(seconds%86400/3600),m=Math.floor(seconds%3600/60);return d?`${d}d${h?' '+h+'h':''}`:h?`${h}h${m?' '+m+'m':''}`:`${Math.max(1,m)}m`}
function date(value,options={}){if(value==null)return '—';return new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',timeZone:'UTC',...options}).format(new Date(typeof value==='number'?value*1000:value))}
export function hoursFor(wrap,tz){const counts=Array(24).fill(0),fmt=new Intl.DateTimeFormat('en-GB',{hour:'2-digit',hourCycle:'h23',timeZone:tz});for(const t of wrap.activityTimes)counts[Number(fmt.format(new Date(t*1000)))]++;const peak=counts.indexOf(Math.max(...counts));return{counts,peak,count:counts[peak],hour:peak===0?'12 AM':peak<12?`${peak} AM`:peak===12?'12 PM':`${peak-12} PM`}}
let sequence=0;
const measure=typeof document==='undefined'?null:document.createElement('canvas').getContext('2d');
export function fitted(value,size,width,family='Sans',weight=500){
 if(!width)return size;
 if(measure)measure.font=`${family==='Serif'?'italic ':''}${weight} ${size}px "Trenchbook ${family}"`;
 const characters=[...String(value)].length;
 const metricWidth=family==='Display'&&/^[+−-]?\$[\d,.]+$/.test(value)?characters*size*.52:0;
 const measured=Math.max(metricWidth,measure?.measureText(String(value)).width??characters*size*.62);
 return measured>width?size*width/measured:size;
}

function thesisHeadline(lines){
 if(!lines?.length)return ['CALLED IT.'];
 if(lines.length>1||lines[0].length<=12)return lines;
 const words=lines[0].trim().split(/\s+/);
 const splits=words.slice(1).map((_,i)=>[words.slice(0,i+1).join(' '),words.slice(i+1).join(' ')]);
 const balanced=options=>options.reduce((best,pair)=>Math.abs(pair[0].length-pair[1].length)<Math.abs(best[0].length-best[1].length)?pair:best);
 const sentences=splits.filter(([first])=>/[.!?]$/.test(first));
 return splits.length?balanced(sentences.length?sentences:splits):lines;
}

export function describeCard(card,wrap,state){
 if(card.kind==='special-edition'){
  const v=card.values,caption=card.specialEdition?.caption||card.description;
  if(v.reportedPnl!=null)return `${caption} ${money(v.reportedPnl,state.amounts,true)} · Fomo-reported position result.`;
  return caption;
 }
 if(wrap.sourceType==='fomo'||card.kind.startsWith('fomo-'))return describeFomoCard(card,wrap,state,money);
 const v=card.values,who=state.handle?`${card.subjectHandle||wrap.profile.handle}’s`:'A wallet’s',token=card.token?.label||'this token';
 switch(card.kind){
  case'cover':if(card.statsGrid?.length)return card.statsGrid.map(item=>`${item.value} ${item.label}`).join(' · ')+'. '+wrap.period.label;return`${who} 2026 trading record. ${wrap.stats.swaps} wallet trades. ${wrap.stats.activeDays} active days. ${wrap.period.label}.`;
  case'soulmate':return`You always found your way back. ${token}: ${v.swap_transactions} trades across ${v.active_days} trading days.`;
  case'top-five':return`Most traded tokens: ${card.tokens.map(t=>t.label).join(', ')}.`;
  case'returning':return`${v.full_exit_cycles} complete exits from ${token}.`;
  case'conviction':return`${token}: ${duration(v.holding_seconds_in_period)} held${v.still_open?`, and still holding on ${date(wrap.period.to,{timeZone:wrap.period.timezone})}`:''}.`;
  case'breakthrough':case'small-position':return state.amounts?`${token}: ${money(v.realized_pnl_usd_gross,true,true)} realized profit before fees${card.entrySpend?`, from ${money(card.entrySpend)} invested`:''}. A trade worth remembering.`:`${token}. A trade worth remembering.`;
  case'clean-exit':return`${token}: your sale was ${num(v.exit_to_subsequent_high)>1?num(v.exit_to_subsequent_high).toFixed(2)+'×':pct(v.exit_to_subsequent_high,false)+' of'} the next day’s high.`;
  case'ran-after':return`${token} climbed ${pct(v.hypothetical_price_change,false)} after you sold.`;
  case'drawdown':return`${token} fell ${pct(v.post_exit_decline,false)} after you sold.`;
  case'character':return`${v.character}. ${v.facts.map(f=>Object.entries(f).map(([k,x])=>k==='median_holding_seconds'?`${duration(num(x))} typical hold`:k==='supported_holding_episodes'?`${x} holding periods`:k==='repeat_exit_cycles'?`${x} complete exits`:k==='active_days'?`${x} active days`:k==='distinct_non_quote_tokens'?`${x} different tokens`:`${x} trades`).join(', ')).join('; ')}.`;
  case'hours':{const h=hoursFor(wrap,state.timezone);return`Your market opened at ${h.hour}. ${h.count} trades in your busiest hour. ${state.timezone.split('/').at(-1).replaceAll('_',' ')} time.`}
  case'eras':return`You had more than one era. ${card.eras.map(e=>`${date(e.from,{timeZone:wrap.period.timezone})}–${date(e.to,{timeZone:wrap.period.timezone})}: ${e.tokens[0]?.label||'a different token'}`).join('. ')}.`;
  case'unusual-day':return`${date(v.day+'T12:00:00Z')} was different. ${v.swap_transactions} trades in a single day.`;
  case'opening-trade':return`It started with a little ${token}. ${date(v.at,{timeZone:wrap.period.timezone})}, your first trade in this period.`;
  case'changed':return`Same you. A different rhythm. ${pct(Math.abs(num(v.frequency_change)),false)} ${num(v.frequency_change)>0?'more':'fewer'} trades in the later period.`;
  case'best-call':return`You put it on the record. ${token}: ${num(v.peak).toFixed(2)}× from your call to its peak on Pump. “${v.quote}”`;
  case'thesis':return`You had a thesis. ${token}: “${v.quote}”${state.amounts?' '+money(v.reportedPnl,true,true)+' realized P&L · Fomo.':''}`;
  case'reciprocal':return`A few familiar faces: ${v.profiles.map(p=>'@'+p.handle).join(', ')}. You follow each other on Fomo.`;
  case'summary':return card.personalRecap?`${who} trading record: ${wrap.stats.swaps} ${wrap.walletLabel==='Wallet'?'Wallet':'Pump-wallet'} trades. ${v.stories.map(s=>s.label+': '+s.token.label+' '+(s.type==='money'?money(s.value,state.amounts,true):s.type==='multiple'?num(s.value).toFixed(2)+'×':s.type==='duration'?duration(num(s.value)):s.value+' trades')+' · '+s.source).join('; ')}. ${wrap.period.label}.`:`${who} trading record: ${wrap.stats.swaps} wallet trades, ${wrap.stats.activeDays} active days${card.character?`, ${card.character.toLowerCase()}`:''}. ${card.tokens.map(t=>t.label).join(', ')}. ${wrap.period.label}.`;
  default:return card.description;
 }
}

export function renderCard(card,wrap,state,{index=0,total=1,bookRecap=null}={}){
 const th=surfaceFor(card),id='c'+(++sequence),v=card.values||{},frame=id+'-frame';
 const mono={family:'Mono',weight:500};
 const integer=n=>Number(n).toLocaleString('en-US');
 const tone=n=>Number(n)<0?th.loss:th.gain;
 const core=name=>'/assets/art/core/'+name+'.png';
 const clipRect=(name,top,bottom)=>`<clipPath id="${name}"><rect x="13" y="${top}" width="514" height="${bottom-top}"/></clipPath>`;
 let clips=clipRect(frame,66,906);
 const stage=(top,bottom)=>{
  const name=id+'-stage';
  clips+=clipRect(name,top,bottom);
  return name;
 };
 const text=(value,x,y,size=18,fill=th.ink,{display=false,weight=500,anchor='start',width=0,opacity=1,motion=null,order=null,copy=true,condense=false,family=display?'Display':'Sans'}={})=>{
  const limit=width||(anchor==='end'?x-32:anchor==='middle'?2*Math.min(x-32,508-x):508-x);
  const role=motion||(display&&size>=50?'metric':y>155&&y<899?'detail':null);
  const fontSize=fitted(value,size,limit*(condense ? .98 : .96),family,display?800:weight);
  const compression=condense&&fontSize<size?`textLength="${limit*.98}" lengthAdjust="spacingAndGlyphs"`:'';
  return `<text ${copy?'':'data-copy-skip="true"'} ${role?`data-motion="${role}"`:''} ${order!==null?`data-order="${order}"`:''} ${compression} x="${x}" y="${y}" fill="${fill}" opacity="${opacity}" font-family="Trenchbook ${family}" font-style="${family==='Serif'?'italic':'normal'}" font-weight="${display?800:weight}" font-size="${condense?size:fontSize}" text-anchor="${anchor}" letter-spacing="${display?'-.45':'-.12'}">${esc(value)}</text>`;
 };
 const head=(lines,y=210,size=73)=>(card.editorialHeadline||lines).map((line,i)=>text(line.toUpperCase(),32,y+i*size*.91,size,th.ink,{display:true,width:476,motion:'headline',order:i})).join('');
 const posterHead=(lines,y,size,{width=476,fill=th.ink,leading=.85,maxLines=lines.length}={})=>{
  const supplied=card.editorialHeadline||lines;
  const headline=maxLines===1?[supplied.join(' ')]:supplied;
  const fontSize=size*Math.min(1,Math.max(1,maxLines-1)/Math.max(1,headline.length-1));
  return headline.map((line,i)=>text(line.toUpperCase(),32,y+i*fontSize*leading,fontSize,fill,{display:true,condense:true,width,motion:'headline',order:i})).join('');
 };
 const compactHead=(lines,y,size,{fill=th.ink,leading=.86,lineBudget=lines.length}={})=>{
  const fontSize=size*Math.min(1,(.7+leading*(lineBudget-1))/(.7+leading*(lines.length-1)));
  return lines.map((line,i)=>text(line.toUpperCase(),32,y-(size-fontSize)*.7+i*fontSize*leading,fontSize,fill,
   {display:true,width:476,motion:'headline',order:i})).join('');
 };
 const ledgerHead=(lines,y,size)=>compactHead(card.editorialHeadline||lines,y,size,{lineBudget:lines.length});
 const label=(s,x,y,anchor='start')=>text(s,x,y,15,th.soft,{weight:500,anchor,family:'Mono',width:anchor==='end'?x-32:508-x});
 const rule=(y,opacity=.18,x2=508)=>`<line x1="32" x2="${x2}" y1="${y}" y2="${y}" stroke="${th.ink}" stroke-opacity="${opacity}"/>`;
 const fadeArt=(art,start,end)=>`<defs><linearGradient id="${id}-fade" gradientUnits="userSpaceOnUse" x1="${start}" x2="${end}" y1="0" y2="0"><stop stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient><mask id="${id}-art-mask" maskUnits="userSpaceOnUse" maskContentUnits="userSpaceOnUse" x="13" y="66" width="514" height="840"><rect x="13" y="66" width="514" height="840" fill="url(#${id}-fade)"/></mask></defs><g mask="url(#${id}-art-mask)">${art}</g>`;
 let logoSequence=0;
 const roundImage=(imageUrl,initial,cx,cy,size=36,foreground=th.ink)=>{
  const radius=size/2,clip=id+'-logo-'+(++logoSequence);initial=String(initial||'?').toUpperCase();
  return `<g aria-hidden="true" data-motion="${size>=100?'hero':'detail'}">${size>=100?'<g data-motion="ambient" data-ambient="float">':''}<circle cx="${cx}" cy="${cy}" r="${radius}" fill="${foreground}" fill-opacity=".12"/>${text(initial,cx,cy+size*.17,size*.44,foreground,{weight:700,anchor:'middle',copy:false})}${imageUrl?`<defs><clipPath id="${clip}"><circle cx="${cx}" cy="${cy}" r="${radius}"/></clipPath></defs><g data-logo-image="true" clip-path="url(#${clip})"><rect x="${cx-radius}" y="${cy-radius}" width="${size}" height="${size}" fill="#fff"/><image href="${esc(imageUrl)}" x="${cx-radius}" y="${cy-radius}" width="${size}" height="${size}" preserveAspectRatio="xMidYMid slice"/></g>`:''}<circle cx="${cx}" cy="${cy}" r="${radius}" fill="none" stroke="${foreground}" stroke-opacity=".18" stroke-width="1.5"/>${size>=100?'</g>':''}</g>`;
 };
 const tokenLogo=(token,cx,cy,size=36,foreground=th.ink)=>roundImage(token?.logoUrl,String(token?.label||'?').replace(/^\$/,'').charAt(0),cx,cy,size,foreground);
 const profileAvatar=(person,cx,cy,size=56)=>roundImage(person.avatarUrl,person.handle[0],cx,cy,size);
 const tickerLabel=token=>token?.label||'This token';
 const stampWidth=(token,size,maxWidth,logoSize)=>Math.min(maxWidth,Math.ceil(
  [...tickerLabel(token)].length*size*.54+28+(token?.logoUrl?logoSize+4:0)));
 const tokenPill=(token,x,y,maxWidth=210,filled=false,{height=42,size=28,fill=filled?th.ink:th.panel,ink=filled?th.bg:th.ink,radius=3}={})=>{
  const logoSize=height-12,w=stampWidth(token,size,maxWidth,logoSize);
  const inset=token?.logoUrl?logoSize+10:0;
  const logo=token?.logoUrl?tokenLogo(token,x+8+logoSize/2,y+height/2,logoSize,ink):'';
  return `<g data-motion="badge"><rect x="${x}" y="${y}" width="${w}" height="${height}" rx="${radius}" fill="${fill}" stroke="${th.ink}" stroke-opacity="${filled?0:.5}"/>${logo}${text(tickerLabel(token),x+(w+inset)/2,y+height/2+size*.34,size,ink,{display:true,condense:true,anchor:'middle',width:w-inset-20})}</g>`;
 };
 const note=(lines,y=838)=>lines.map((s,i)=>text(s,32,y+i*22,15,th.soft,{width:470})).join('');
 const eventDate=value=>date(value,{timeZone:wrap.period.timezone});
 const ticker=card.token?.label||'This token';
 const storyHead=(kind,values={},y=205,size=68)=>head(cardHeadline(kind,{token:ticker,...values}),y,size);
 const panel=(y,height,fill=th.panel,opacity=.38)=>`<rect x="32" y="${y}" width="476" height="${height}" fill="${fill}" stroke="${th.ink}" stroke-opacity="${opacity}" stroke-width="1.5"/>`;
 const dividers=(path,opacity=.38)=>`<path d="${path}" fill="none" stroke="${th.ink}" stroke-opacity="${opacity}"/>`;
 const stamp=(value,y,height,size)=>`<rect x="32" y="${y}" width="476" height="${height}" fill="${th.ink}"/>`
  +text(value,270,y+(height+size*.7)/2,size,th.bg,{display:true,anchor:'middle',width:440});
 const statsPanel=(stats,y,height,split=270,size=86)=>panel(y,height)+(stats.length>1?dividers(`M${split} ${y}v${height}`):'')
  +stats.map(([value,title,color=th.ink],i)=>{
   const x=(i?split:32)+17,width=(stats.length===1?476:i?508-split:split-32)-34;
   return text(value,x,y+height-45,size,color,{display:true,width})+text(title,x,y+height-17,16,th.ink,{...mono,width});
  }).join('');
 function mutualDirectory(isFomo){
  const profiles=v.profiles.slice(0,4),count=profiles.length;
  const attribution=['OBSERVED RECIPROCAL FOLLOWS · FOMO',!isFomo&&v.observedOn?eventDate(v.observedOn+'T12:00:00Z').toUpperCase():''].filter(Boolean).join(' · ');
  const status=(x,y)=>`<rect x="${x-44}" y="${y-15}" width="88" height="30" rx="2" fill="none" stroke="${th.ink}"/>`
   +text('MUTUAL',x,y+5,15,th.ink,{...mono,anchor:'middle',width:78});
  let out=ledgerHead(['IN YOUR','ORBIT.'],176,118)
   +text(isFomo?'MUTUAL FOLLOWS · FOMO':'MUTUAL ORBIT',32,316,17,th.ink,mono)+rule(328,1)
   +panel(346,424,th.tableBg,1);
  if(count===1){
   const [profile]=profiles;
   out+=profileAvatar(profile,270,506,160)
    +text('@'+profile.handle,270,657,56,th.ink,{display:true,anchor:'middle',width:434})
    +dividers('M32 693H508',.75)+status(270,718)
    +text(attribution,270,756,14,th.ink,{...mono,anchor:'middle',width:440});
  }else{
   const rowHeight=count===4?88:count===3?98:160,bottom=384+count*rowHeight;
   out+=dividers(`M84 346V${bottom}M390 346V${bottom}M32 ${bottom}H508`,.75)
    +text('#',58,371,15,th.ink,{...mono,anchor:'middle',width:42})
    +text('HANDLE',100,371,15,th.ink,mono)
    +text('STATUS',449,371,15,th.ink,{...mono,anchor:'middle',width:100});
   profiles.forEach((profile,i)=>{
    const y=384+i*rowHeight,cy=y+rowHeight/2;
    out+=`<g data-motion="row" data-order="${i}">`+dividers(`M32 ${y}H508`,.65)
     +text(String(i+1).padStart(2,'0'),58,cy+7,21,th.ink,{...mono,anchor:'middle',width:42})
     +profileAvatar(profile,127,cy,62)
     +text('@'+profile.handle,171,cy+13,38,th.ink,{display:true,width:206})+status(449,cy)+'</g>';
   });
   out+=text(attribution,270,(bottom+770)/2+5,14,th.ink,{...mono,anchor:'middle',width:440});
  }
  return out+stamp(`${integer(count)} MUTUAL${count===1?'':'S'} ON THE TAPE.`,796,78,44);
 }
 function repeatLedger(isFomo){
  const cycles=(isFomo?v.episodes||[]:card.cycles||[]).slice(-3);
  const rowHeight=192/Math.max(1,cycles.length);
  let out=ledgerHead(['BACK FOR','MORE.'],176,118)
   +panel(322,188,th.tableBg,1)+dividers('M256 322V510',.75)
   +tokenPill(card.token,48,368,192,true,{height:56,size:41,radius:0})
   +text(isFomo?'REPEAT TOKEN':'RETURN VISITOR',48,465,17,th.ink,{...mono,width:192})
   +text(integer(isFomo?v.count:v.full_exit_cycles),276,440,116,th.ink,{display:true,width:212})
   +text(isFomo?'CLOSED POSITIONS':'COMPLETE EXITS',278,479,17,th.ink,{...mono,width:210})
   +panel(534,232,th.tableBg,1)+dividers('M184 534V766M346 534V766M32 574H508',.75);
  for(const [title,x] of [['RECENT CYCLES',48],['OPENED',200],['CLOSED',362]])out+=text(title,x,560,15,th.ink,{...mono,width:130});
  cycles.forEach((cycle,i)=>{
   const y=574+i*rowHeight,cy=y+rowHeight/2,held=!isFomo&&cycle.holdingSeconds!=null;
   out+=`<g data-motion="row" data-order="${i}">`+(i?dividers(`M32 ${y}H508`,.65):'')
    +text(String(i+1).padStart(2,'0'),48,cy+7,21,th.ink,mono)
    +text(cycle.openedAt?eventDate(cycle.openedAt).toUpperCase():isFomo?'—':'HELD EARLIER',200,cy+(held?-2:7),23,th.ink,{...mono,width:132})
    +(held?text('HELD '+duration(cycle.holdingSeconds).toUpperCase(),200,cy+19,13,th.soft,{...mono,width:132}):'')
    +text(eventDate(cycle.closedAt).toUpperCase(),362,cy+7,23,th.ink,{...mono,width:130})+'</g>';
  });
  return out+stamp(isFomo?"COULDN'T STAY AWAY.":'FULL EXITS ON RECORD.',798,76,48);
 }
 function recapPoster({stats,exhibits,status,activity=[]}){
  const headline=card.editorialHeadline||['2026','ON RECORD.'];
  const size=headline.length>2?Math.min(108,192/(.86*(headline.length-1))):108;
  const editions=wrap.specialEditionsUnlocked?.length||0;
  let out=engraving(core('columns'),243,66,308,343,{opacity:.22,preserve:'xMaxYMin slice',clip:frame})
   +compactHead(headline,headline.length>2?153:192,size,{leading:headline.length>2?.80:.86})
   +statsPanel(stats,346,154);
  exhibits.forEach(({title,token,metric,color=th.gain,source},i)=>{
   const y=524+i*(activity.length?130:150),logo=token?.logoUrl,left=logo?116:49;
   const wideMetric=metric.length>=10,metricWidth=wideMetric?300:244,tickerWidth=(wideMetric?224:252)-left;
   out+=`<g data-motion="row" data-order="${i}">`+panel(y,118)
    +`<rect x="32" y="${y}" width="4" height="118" fill="${color}"/>`
    +(logo?tokenLogo(token,75,y+59,54):'')
    +text(title.toUpperCase(),left,y+31,15,th.ink,{...mono,width:492-left})
    +(token?text(token.label,left,y+75,36,th.ink,{display:true,width:metric?tickerWidth:350}):'')
    +(metric?text(metric,492,y+79,56,color,{display:true,anchor:'end',width:metricWidth}):'')
    +(source?text(source.toUpperCase(),left,y+100,12,th.soft,{...mono,width:490-left}):'')+'</g>';
  });
  if(activity.length){
   const y=exhibits.length===2?788:exhibits.length===1?672:524;
   out+=panel(y,44)+dividers(`M270 ${y}v44`);
   activity.forEach((item,i)=>{out+=text(item,i?286:48,y+28,15,th.ink,{...mono,width:205})});
  }
  const record=[status,editions?`${integer(editions)} SPECIAL EDITION${editions===1?'':'S'} UNLOCKED`:''].filter(Boolean).join(' · ');
  return out+panel(850,42)+text(record.toUpperCase(),270,876,15,th.ink,{...mono,anchor:'middle',width:450});
 }
 function tradeRhythm(activity){
  const all=activity?.days||[];if(!all.length)return '';
  const days=all.length<=5?all:[0,1,2,3,4].map(i=>all[Math.round(i*(all.length-1)/4)]);
  const countMode=days.some(d=>d.sides.length>(days.length>3?4:8)),max=Math.max(1,...days.flatMap(d=>[d.buys,d.sells]));
  let out='',order=0;
  days.forEach((day,i)=>{
   const cx=days.length===1?270:days.length===2?135+i*270:64+i*404/(days.length-1);
   const marks=countMode?[['buy',day.buys],['sell',day.sells]].filter(([,n])=>n>0):day.sides.map(side=>[side,1]);
   const width=countMode?18:12,gap=8,total=marks.length*width+(marks.length-1)*gap;
   marks.forEach(([side,count],j)=>{const x=cx-total/2+j*(width+gap),height=countMode?Math.max(4,count/max*68):68;
    out+=`<rect data-motion="bar" data-axis="y" data-order="${order++}" data-stagger="80" x="${x}" y="${560-height}" width="${width}" height="${height}" rx="${width/2}" fill="${side==='buy'?th.gain:th.loss}"/>`;
    if(countMode)out+=text(count,x+width/2,550-height,16,th.ink,{weight:650,anchor:'middle'});
   });
   out+=text(date(day.date+'T12:00:00Z')+',',cx,588,18,th.ink,{anchor:'middle',width:90})+text(day.date.slice(0,4),cx,612,18,th.ink,{anchor:'middle'});
  });
  out+=`<rect x="32" y="644" width="11" height="24" rx="5.5" fill="${th.gain}"/>`+text('Buy',54,663,18,th.ink,{weight:550})+`<rect x="125" y="644" width="11" height="24" rx="5.5" fill="${th.loss}"/>`+text('Sell',147,663,18,th.ink,{weight:550});
  if(all.length>days.length||countMode)out+=text([all.length>days.length?`${days.length} of ${all.length} trading days`:'',countMode?'Trades per day':''].filter(Boolean).join(' · '),508,663,13,th.soft,{anchor:'end',width:250});
  return out;
 }
 function weeklyActivity(y=476,base=626){
  const weeks=wrap.activityWeeks||[];if(!weeks.length)return '';
  const max=Math.max(1,...weeks.map(w=>w.trades)),gap=6,bw=Math.min(54,(476-gap*(weeks.length-1))/weeks.length),total=weeks.length*bw+(weeks.length-1)*gap,start=32+(476-total)/2;
  let out=label('Your trading weeks',32,y-25)+label(`${wrap.stats.swaps} trades`,508,y-25,'end');
  weeks.forEach((week,i)=>{const height=Math.max(2,week.trades/max*(base-y));out+=`<rect data-motion="bar" data-axis="y" data-order="${i}" x="${start+i*(bw+gap)}" y="${base-height}" width="${bw}" height="${height}" rx="3" fill="${th.ink}" fill-opacity="${week.trades ? .85 : .15}"/>`});
  out+=text(date(weeks[0].date+'T12:00:00Z'),32,base+26,14,th.soft)+text(date(weeks.at(-1).date+'T12:00:00Z'),508,base+26,14,th.soft,{anchor:'end'});
  return out;
 }
 function plot(y=570,h=195){
  const graph=card.chart;if(!graph||graph.points.length<2)return note(['See this trade in your receipts.'],y+70);
  const points=graph.points,first=points[0],last=points.at(-1),all=points.map(p=>p.value);
  const low=Math.min(...all,num(v.window?.low??Math.min(...all))),high=Math.max(...all,num(v.window?.high??Math.max(...all))),span=(high-low)||high*.1||1;
  const x=p=>49+(p.time-first.time)/Math.max(1,last.time-first.time)*444,yy=p=>y+h-((p.value-low)/span*.88+.06)*h;
  const xy=points.map(p=>[x(p),yy(p)]),up=last.value>=first.value,color=up?th.gain:th.loss;
  let out=`<rect x="32" y="${y}" width="476" height="${h}" fill="${th.panel}" stroke="${th.ink}"/>`;
  for(let k=1;k<12;k++)out+=`<path d="M${32+k*476/12} ${y}v${h}" stroke="${th.ink}" stroke-opacity=".12"/>`;
  const tagY=y-31;
  const callout=`<path d="M49 ${xy[0][1]}L70 ${tagY+10}" stroke="${th.ink}"/><rect x="70" y="${tagY}" width="139" height="23" fill="${th.ink}"/>`+text('YOU SOLD HERE',79,tagY+16,13,th.bg,{family:'Mono'});
  for(let k=0;k<3;k++)out+=`<line x1="32" x2="508" y1="${y+k*h/2}" y2="${y+k*h/2}" stroke="${th.ink}" stroke-opacity=".11"/>`;
  out+=`<path data-motion="area" d="M${xy.map(p=>p.join(' ')).join(' L')} L${xy.at(-1)[0]} ${y+h} L${xy[0][0]} ${y+h}Z" fill="${color}" fill-opacity=".07"/>`;
  for(let k=1;k<xy.length;k++)out+=`<path data-motion="trace" data-step="${k-1}" data-steps="${xy.length-1}" pathLength="1" d="M${xy[k-1].join(' ')} L${xy[k].join(' ')}" fill="none" stroke="${points[k].value>=points[k-1].value?th.gain:th.loss}" stroke-width="4.5" stroke-linecap="round"/>`;
  out+=`<circle data-motion="dot" data-at="start" cx="${xy[0][0]}" cy="${xy[0][1]}" r="6.5" fill="${th.loss}" stroke="${th.bg}" stroke-width="2"/><circle data-motion="dot" data-at="end" cx="${xy.at(-1)[0]}" cy="${xy.at(-1)[1]}" r="6.5" fill="${color}" stroke="${th.bg}" stroke-width="2"/>`;
  out+=callout+text('You sold',32,y+h+27,15,th.loss,{weight:650})+text('Later',508,y+h+27,15,color,{weight:650,anchor:'end'});
  out+=text(price(first.value,state.amounts),32,y+h+51,20,th.ink,{weight:650,width:210})+text(price(last.value,state.amounts),508,y+h+51,20,color,{weight:650,anchor:'end',width:210});
  return out;
 }
 let content='';
 if(!['cover','thesis','fomo-thesis','best-call','special-edition'].includes(card.kind)){
  if(wrap.sourceType==='fomo'||card.kind.startsWith('fomo-'))content=fomoContent(card,wrap,state,{
   text,head,posterHead,ledgerHead,label,rule,note,tokenLogo,tokenPill,profileAvatar,money,price,pct,date,th,
   mono,integer,panel,dividers,statsPanel,mutualDirectory,repeatLedger,recapPoster});
  else switch(card.kind){
   case'soulmate':
    content=storyHead('soulmate',{},205,68);
    content+=tokenLogo(card.token,76,411,88)+text(ticker,137,440,86,th.ink,{display:true,width:370})+tradeRhythm(card.tradeDays);
    content+=text(v.swap_transactions,32,770,90,th.ink,{display:true})+text('trades',34,800,18,th.ink)+text(v.active_days,347,770,90,th.ink,{display:true})+text('trading days',349,800,18,th.ink)+note([card.factualCopy?'Your trading activity, on record.':'You kept finding your way back.'],856);
    break;
   case'top-five':
    content=storyHead('top-five',{},210,73);
    content+=label('Token',132,357)+label('Trades',508,357,'end');
    card.tokens.forEach((t,i)=>{const y=405+i*86;content+=`<g data-motion="row" data-order="${i}">`+text(String(i+1).padStart(2,'0'),32,y,25,th.soft,{display:true})+tokenLogo(t,100,y+1,40)+text(t.label,132,y,35,th.ink,{display:true,width:310})+text(t.swap_transactions,508,y,34,th.ink,{display:true,anchor:'end'})+text(`${t.active_days} active ${t.active_days===1?'day':'days'}`,133,y+25,14,th.soft);if(i<4)content+=rule(y+45);content+='</g>'});
    content+=note(['Ranked by active days, then swaps.'],864);break;
   case'returning':content=repeatLedger(false);break;
   case'conviction':break;
   case'breakthrough':case'small-position':{
    content=storyHead(card.kind,{},205,64)+tokenPill(card.token,32,355,200);
    const gain=num(v.realized_pnl_usd_gross);content+=text(money(gain,state.amounts,true),32,520,112,gain>=0?th.gain:th.loss,{display:true,width:475})+label('Realized profit · before fees',34,559);
    if(card.entrySpend!=null){const max=Math.max(gain,num(card.entrySpend)),x=32,width=476;content+=label('Total entry spend',32,616)+text(money(card.entrySpend,state.amounts),508,616,22,th.ink,{weight:650,anchor:'end'})+`<rect x="${x}" y="634" width="${width}" height="17" rx="8.5" fill="${th.ink}" fill-opacity=".09"/><rect data-motion="bar" x="${x}" y="634" width="${Math.max(8,num(card.entrySpend)/max*width)}" height="17" rx="8.5" fill="${th.ink}" fill-opacity=".48"/>`+label('Realized gain',32,704)+text(money(gain,state.amounts,true),508,704,22,th.gain,{weight:650,anchor:'end'})+`<rect x="${x}" y="722" width="${width}" height="17" rx="8.5" fill="${th.ink}" fill-opacity=".09"/><rect data-motion="bar" x="${x}" y="722" width="${Math.max(8,gain/max*width)}" height="17" rx="8.5" fill="${th.gain}"/>`}
    content+=note(['A trade worth remembering.'],850);break;
   }
   case'clean-exit':
    content=storyHead('clean-exit',{},205,64)+tokenPill(card.token,32,355,205)+text(num(v.exit_to_subsequent_high)>1?num(v.exit_to_subsequent_high).toFixed(2)+'×':pct(v.exit_to_subsequent_high,false),32,522,107,th.gain,{display:true,width:475})+label((num(v.exit_to_subsequent_high)>1?'':'of ')+"the next day’s high",34,561)+plot(610,155)+note(['Historical high · next 24h'],864);break;
   case'ran-after':
    content=tokenPill(card.token,32,355,205)+text(pct(v.hypothetical_price_change),32,522,107,th.gain,{display:true,width:475})+label('price rise after you sold',34,561)+plot(610,155)+note(['Historical prices · after exit'],864);break;
   case'drawdown':
    content=storyHead('drawdown',{},205,64)+tokenPill(card.token,32,355,205)+text('−'+pct(v.post_exit_decline,false),32,522,107,th.loss,{display:true,width:475})+label('price drop after you sold',34,561)+plot(610,155)+note(['Historical low · after exit'],864);break;
   case'character':{
    const lines=String(v.character).split(' ');content+=head(lines.length>1?[lines.slice(0,-1).join(' '),lines.at(-1)+'.']:[lines[0]+'.'],244,109);
    content+=weeklyActivity();const facts=v.facts.filter(f=>Object.values(f).every(x=>x!==null&&x!==''&&Number.isFinite(Number(x)))).slice(0,2);
    const factLabels={repeat_exit_cycles:'complete exits',active_days:'active days',distinct_non_quote_tokens:'different tokens',median_holding_seconds:'typical hold',supported_holding_episodes:'holding periods'};
    facts.forEach((f,i)=>{const[key,value]=Object.entries(f)[0],x=32+i*260;content+=text(key.endsWith('_seconds')?duration(num(value)):value,x,733,79,th.ink,{display:true,width:215})+label(factLabels[key]||'swap transactions',x,765)});
    content+=note([v.character==='Patient conviction'?'You give your ideas time.':v.character==='Return visitor'?'Some bags keep calling you back.':'Your habits have a character of their own.'],864);break;
   }
   case'hours':{
    const h=hoursFor(wrap,state.timezone);content=storyHead('hours',{hour:h.hour},205,70)+label(`Your busiest hour · ${state.timezone.split('/').at(-1).replaceAll('_',' ')}`,34,399);
    const max=Math.max(1,...h.counts),x=32,base=751,w=476,gap=4,bw=(w-gap*23)/24;
    h.counts.forEach((n,i)=>{const bh=n/max*258;content+=`<rect data-motion="bar" data-axis="y" data-order="${i}" x="${x+i*(bw+gap)}" y="${base-Math.max(n?3:1,bh)}" width="${bw}" height="${Math.max(n?3:1,bh)}" rx="3" fill="${i===h.peak?th.ink:th.soft}" fill-opacity="${n?i===h.peak?1:.6:.18}"/>`});
    for(const i of [0,6,12,18])content+=text(String(i).padStart(2,'0'),x+i*(bw+gap)+bw/2,780,14,th.soft,{anchor:'middle'});
    content+=text('24h',508,780,14,th.soft,{anchor:'end'})+note([`${h.count} trades in your busiest hour.`,'Grouped by local hour.'],837);break;
   }
   case'eras':
    content=storyHead('eras');
    card.eras.forEach((era,i)=>{const y=380+i*218;content+=`<g data-motion="row" data-order="${i}"><rect x="32" y="${y}" width="476" height="192" rx="13" fill="${th.ink}" fill-opacity="${i?.13:.07}"/>`+label(`${date(era.from)} – ${date(era.to)}`,51,y+31)+tokenLogo(era.tokens[0],78,y+82,54)+text(era.tokens[0]?.label||'A new chapter',121,y+98,46,th.ink,{display:true,width:366})+text(`${era.swap_transactions} trades`,51,y+137,19,th.ink,{weight:600})+'</g>';});
    content+=note(['Trading activity by period.'],864);break;
   case'unusual-day':
    content=storyHead('unusual-day',{day:date(v.day+'T12:00:00Z')})+text(v.swap_transactions,32,535,149,th.ink,{display:true})+label('trades in a single day',34,574);
    content+=rule(626)+text(num(v.median_daily_transactions)>0?num(v.median_daily_transactions):wrap.stats.activeDays,33,720,67,th.ink,{display:true})+label(num(v.median_daily_transactions)>0?'trades on a typical day':'days you traded',34,751)+note(['Single-day activity on record.'],864);break;
   case'opening-trade':
    content=storyHead('opening-trade',{},205,65)+tokenLogo(card.token,80,425,96)+text(ticker,146,449,72,th.ink,{display:true,width:360})+text(eventDate(v.at),32,595,78,th.ink,{display:true})+label('your first trade in this period',34,632);
    if(card.openingTrade){const trade=card.openingTrade,n=num(trade.quantity),quantity=n>=1e6?(n/1e6).toFixed(2)+'M':n>=1e3?(n/1e3).toFixed(2)+'K':n.toLocaleString('en-US',{maximumSignificantDigits:4});content+=rule(669)+text(quantity,32,750,65,th.ink,{display:true,width:250})+label('tokens '+(trade.side==='buy'?'bought':'sold'),34,783)+text(new Intl.DateTimeFormat('en-US',{hour:'numeric',minute:'2-digit',timeZone:wrap.period.timezone}).format(new Date(v.at)),326,749,35,th.ink,{display:true,width:180})+label(wrap.period.timezone.split('/').at(-1).replaceAll('_',' '),328,783)}
    content+=note(['First indexed trade.'],864);break;
   case'changed':{
    const change=num(v.frequency_change);content=storyHead('changed')+text(pct(Math.abs(change),false),32,496,115,th.ink,{display:true,width:472})+label(`${change>0?'more':'fewer'} trades in the later period`,34,539);
    const max=Math.max(v.early_swap_transactions,v.late_swap_transactions);[['Early period',v.early_swap_transactions],['Late period',v.late_swap_transactions]].forEach(([s,n],i)=>{const y=612+i*98;content+=label(s,32,y)+text(n,508,y,25,th.ink,{display:true,anchor:'end'})+`<rect data-motion="bar" data-order="${i}" x="32" y="${y+19}" width="${476*n/max}" height="19" rx="9" fill="${th.ink}" fill-opacity="${i?1:.35}"/>`});
    content+=note(['Trade frequency by period.'],864);break;
   }
   case'reciprocal':content=mutualDirectory(false);break;
   case'summary':{
    const stats=[[integer(wrap.stats.swaps),'TRADES'],[integer(wrap.stats.activeDays),'ACTIVE DAYS']];
    if(card.personalRecap){
     const exhibits=v.stories.map(s=>({title:s.label,token:s.token,source:s.source,
      metric:s.type==='money'?money(s.value,state.amounts,true):s.type==='multiple'?num(s.value).toFixed(2)+'×':s.type==='duration'?duration(num(s.value)):integer(s.value)+' TRADES',
      color:s.type==='money'?tone(s.value):th.gain}));
     content=recapPoster({stats,exhibits,status:v.socialNote||'Selected moments on record.'});
    }else{
     const {soulmate,bestCall,longestHoldSeconds}=card.highlights||{};
     const exhibits=[];
     if(soulmate)exhibits.push({title:'Token soulmate',token:soulmate,metric:'',source:wrap.walletLabel||'Wallet',color:th.ink});
     if(bestCall)exhibits.push({title:'Best public call',token:bestCall.token,metric:num(bestCall.peak).toFixed(2)+'×',source:'Pump · historical peak'});
     const activity=[integer(wrap.stats.tokens)+' TOKENS TRADED',longestHoldSeconds!=null?duration(longestHoldSeconds).toUpperCase()+' LONGEST HOLD':'FIRST TRADE · '+eventDate(wrap.stats.firstTradeAt).toUpperCase()];
     content=recapPoster({stats,exhibits,activity,status:'Your trades on record.'});
    }
    break;
   }
   default:content=head([card.title]);
  }
 }
 const edition=card.specialEdition;
 const who=state.handle?(card.subjectHandle||wrap.profile.handle):'TRADER';
 const art=edition?.art||(card.kind==='cover'?core('liberty'):['thesis','fomo-thesis','best-call'].includes(card.kind)?core('oracle'):card.kind==='conviction'?core('atlas'):card.kind==='ran-after'?core('winged-nike'):card.kind==='fomo-position'&&Number(v.reportedPnl)<0?core('icarus'):null);
 if(card.kind==='special-edition'&&edition){
  const count=[['tradeCount','TRADE'],['closedPositionCount','CLOSED POSITION'],['openPositionCount','OPEN POSITION']]
   .filter(([key])=>v[key]!=null).map(([key,noun])=>`${integer(v[key])} ${noun}${Number(v[key])===1?'':'S'}`).join(' · ');
  const hasResult=v.reportedPnl!=null;
  const result=hasResult?money(v.reportedPnl,state.amounts,true):count;
  const dates=[...new Set([v.firstAt,v.lastAt].filter(Boolean).map(eventDate))].join(' – ');
  const trump=edition.id==='trump',paper=th===bone;
  const panoramic=['fartcoin','ansem','whitewhale'].includes(edition.id);
  const artClip=stage(trump?66:261,646);
  const etching=trump
   ?fadeArt(engraving(art,178,89,380,585,{preserve:'xMidYMin slice',clip:artClip}),199,333)
   :engraving(art,13,261,514,panoramic?414:397,{preserve:panoramic?'xMidYMin slice':'xMidYMax meet',clip:artClip});
  content=etching+posterHead(trump?['YOU','WERE','THERE.']:edition.headline,trump?190:154,trump?127:118,{width:trump?268:476})+rule(646,.65);
  const returnDate=(paper?[v.returnRatio!=null?pct(v.returnRatio)+' RETURN':'',v.resultAt?eventDate(v.resultAt):'']
   :[v.returnRatio!=null?'RETURN '+pct(v.returnRatio):'',v.resultAt?eventDate(v.resultAt):'']).filter(Boolean);
  if(paper){
   const height=54,size=34,maxWidth=202,stamp=stampWidth(card.token,size,maxWidth,height-12);
   const meta=(hasResult?returnDate:[count,card.token?.network]).filter(Boolean).join(' · ').toUpperCase();
   content+=tokenPill(card.token,32,682,maxWidth,true,{height,size,radius:0})
    +text(result,508,731,hasResult?82:63,hasResult?tone(v.reportedPnl):th.ink,{display:true,anchor:'end',width:476-stamp-19})
    +rule(752,.28)+text(meta,270,779,17,'#2A2825',{...mono,anchor:'middle',width:476})
    +`<rect x="32" y="806" width="476" height="78" fill="${th.ink}"/>`
    +text(edition.caption.toUpperCase(),270,858,38,th.bg,{display:true,condense:true,anchor:'middle',width:440});
  }else{
   const meta=(hasResult?returnDate:[dates,card.token?.network]).filter(Boolean).join('  |  ').toUpperCase();
   content+=tokenPill(card.token,32,662,282,true,{height:44,size:32,fill:trump?vermilion.bg:bone.bg,ink:obsidian.bg})
    +text(result,32,786,hasResult?98:86,hasResult?tone(v.reportedPnl):th.ink,{display:true,condense:true,width:476})
    +rule(802,.28)+text(meta,32,831,18,th.ink,{...mono,width:476})
    +rule(848,.28)+text(edition.caption,32,882,18,'#E5E2DC',{width:476});
  }
 }else if(card.kind==='cover'){
  const stats=wrap.sourceType==='fomo'?[[v.positions,'POSITIONS CLOSED'],[v.tokens,'TOKENS TRADED']]:card.statsGrid?.length?card.statsGrid.slice(0,bookRecap?2:3).map(item=>[item.value,item.label.toUpperCase()]):[[wrap.stats.swaps,'TRADES'],[wrap.stats.activeDays,'ACTIVE DAYS']];
  // The tall crop leaves a column for the stats and keeps the torch inside the frame.
  content=fadeArt(engraving(art,248,74,337,bookRecap?636:865,{preserve:'none',clip:bookRecap?stage(66,700):frame}),248,341)
   +posterHead(cardHeadline('cover'),204,118,{width:326,leading:.84});
  stats.forEach(([value,title],i)=>{
   if(value==null)return;
   const dense=!!bookRecap||stats.length>2,top=(bookRecap?449:dense?510:529)+i*(bookRecap?113:dense?117:139);
   content+=rule(top,.68,244)+text(integer(value),32,top+(dense?64:74),dense?68:80,th.ink,{display:true,width:211})
    +text(title,32,top+(dense?89:105),18,th.ink,{...mono,width:211});
  });
  if(bookRecap){
   const recap=bookRecap.values||{};
   const stories=bookRecap.personalRecap?(recap.stories||[]):[
    ...[recap.highlight,recap.toughest].filter(Boolean).map((position,i)=>({token:position.token,value:position.reportedPnl,type:'money',label:i?'Featured loss':'Featured win',source:'Fomo · reported result'}))
   ];
   stories.slice(0,2).forEach((story,i)=>{
    const y=704+i*93,metric=story.type==='money'?money(story.value,state.amounts,true):story.type==='multiple'?num(story.value).toFixed(2)+'×':story.type==='duration'?duration(num(story.value)):integer(story.value)+' TRADES';
    const color=story.type==='money'?tone(story.value):th.gain;
    content+=rule(y,.6)+tokenLogo(story.token,55,y+43,42)
     +text(story.token?.label||story.label,86,y+39,33,th.ink,{display:true,width:195})
     +text(metric,508,y+42,43,color,{display:true,anchor:'end',width:220})
     +text(story.source,86,y+69,13,th.ink,{width:422});
   });
  }
 }else if(['thesis','fomo-thesis','best-call'].includes(card.kind)){
  const call=card.kind==='best-call',metric=call?num(v.peak).toFixed(2)+'×':money(v.reportedPnl,state.amounts,true);
  const [entry,exit]=call?[v.price,v.peakPrice]:[v.entryPrice,v.exitPrice];
  const words=`“${String(v.quote||'').trim()}”`.split(/\s+/),lines=[];let line='';
  for(const word of words){
   const next=line?line+' '+word:word;
   if(line&&fitted(next,35,198,'Serif',400)<35){lines.push(line);line=word}else line=next;
  }
  if(line)lines.push(line);
  const headline=thesisHeadline(card.editorialHeadline),stacked=headline.length>1;
  const quoteStart=stacked?319:280;
  const quoteStep=Math.min(40,(538-quoteStart)/Math.max(1,lines.length-1));
  const [artX,artW,artH]=edition?[238,305,416]:[234,303,403];
  const artY=stacked?271:208;
  const quote=lines.map((s,i)=>text(s,32,quoteStart+i*quoteStep,Math.min(35,quoteStep*.88),th.ink,{family:'Serif',weight:400,width:198})).join('');
  const hasLogo=Boolean(card.token?.logoUrl);
  content=fadeArt(engraving(art,artX,artY,artW,artH-(stacked?63:0),{preserve:edition?'xMidYMin slice':'xMaxYMax meet',clip:stage(artY,594)}),artX,artX+47)
   +(card.editorialHeadline?.length?compactHead(headline,stacked?162:172,112,{fill:th.accent,lineBudget:2})
    :posterHead(headline,172,132,{fill:th.accent}))
   +quote+text((eventDate(v.at)+' · ON RECORD').toUpperCase(),32,570,16,th.ink,{...mono,width:226})+rule(594,.65)
   +(hasLogo?tokenLogo(card.token,52,625,37):'')
   +text(ticker,hasLogo?80:32,645,52,th.accent,{display:true,width:hasLogo?428:476})+rule(660,.45)
   +text(metric,32,742,96,call?th.gain:tone(v.reportedPnl),{display:true,condense:true,width:476})+rule(759,.45);
  const basis=call?'FROM CALL TO HISTORICAL PEAK':'REALIZED P&L · FOMO';
  if(v.returnRatio!=null){
   content+=text(pct(v.returnRatio),32,820,57,tone(v.reportedPnl),{display:true,width:325})
    +text(basis,508,811,15,th.ink,{...mono,anchor:'end',width:171})+rule(842,.45);
  }else content+=text(basis,32,808,16,th.ink,{...mono,width:476})+rule(832,.45);
  if(entry!=null||exit!=null){
   const [entryLabel,exitLabel]=call?['AT CALL','AT PEAK']:['AVG ENTRY','AVG EXIT'];
   const prices=[entry!=null?entryLabel+' '+price(entry,state.amounts):'',exit!=null?exitLabel+' '+price(exit,state.amounts):''];
   const priceTone=entry!=null&&exit!=null?(num(exit)>=num(entry)?th.gain:th.loss):th.ink;
   content+=text(prices[0],32,879,16,th.ink,{...mono,width:225})
    +(entry!=null&&exit!=null?text('|',270,879,16,th.ink,{...mono,anchor:'middle',width:20}):'')
    +text(prices[1],508,879,16,priceTone,{...mono,anchor:'end',width:225});
  }
 }else if(card.kind==='conviction'){
  const status=v.still_open?'STILL HOLDING':'POSITION CLOSED';
  content=fadeArt(engraving(art,190,72,356,490,{preserve:'xMaxYMin meet',clip:stage(66,540)}),209,284)
   +posterHead(cardHeadline('conviction'),180,118,{width:255})+rule(540,.65)
   +tokenPill(card.token,32,570,168,true,{height:54,size:34,radius:7})
   +`<path d="M218 558V663" stroke="${th.ink}" stroke-opacity=".6"/>`
   +text(duration(v.holding_seconds_in_period),242,628,95,th.ink,{display:true,condense:true,width:266})
   +text('LONGEST HOLD',244,660,20,th.ink,mono)
   +`<path data-motion="trace" pathLength="1" d="M122 720H418" stroke="${th.ink}" stroke-width="2"/>`
   +[122,196,270,344,418].map((x,i)=>`<circle data-motion="dot" data-at="${i===4?'end':'start'}" cx="${x}" cy="720" r="5" fill="${th.ink}"/>`).join('')
   +text(eventDate(v.episode_opened_at).toUpperCase(),32,726,17,th.ink,{...mono,width:83})
   +text((v.still_open?eventDate(wrap.period.to):'CLOSED').toUpperCase(),508,726,17,th.ink,{...mono,anchor:'end',width:83})
   +`<g data-motion="badge"><rect x="154" y="770" width="232" height="48" rx="9" fill="${th.ink}"/>`
   +text(status,270,804,29,th.bg,{display:true,anchor:'middle',width:203})+'</g>'
   +rule(852,.45)+text('HOLDING PERIOD ON RECORD',270,878,16,th.ink,{...mono,anchor:'middle',width:476});
 }else if(card.kind==='ran-after'){
  content=engraving(art,252,72,278,340,{preserve:'xMaxYMax meet',clip:frame})
   +posterHead(cardHeadline('ran-after'),177,111,{width:240})+content;
 }else if(card.kind==='fomo-position'&&art){
  const loss=Number(v.reportedPnl)<0,panel=loss&&!edition?th.panel:th.bg;
  content=engraving(art,edition?316:268,edition?111:144,edition?217:262,edition?312:306,
   {preserve:'xMaxYMax meet',clip:stage(66,435)})
   +posterHead(loss?['PAID THE','TUITION.']:['THIS ONE','PRINTED.'],177,108,{width:loss?254:284})
   +tokenPill(card.token,32,344,238,true)
   +`<rect x="28" y="435" width="484" height="443" fill="${panel}" stroke="${th.ink}" stroke-opacity=".6"/>`
   +text(money(v.reportedPnl,state.amounts,true),44,555,92,tone(v.reportedPnl),{display:true,width:450})
   +label('REALIZED P&L · FOMO',45,593)
   +(v.returnRatio!=null?text(pct(v.returnRatio),44,661,57,tone(v.reportedPnl),{display:true,width:253})+label('RETURN ON FOMO COST BASIS',45,687):'')
   +(v.basis!=null?text(money(v.basis,state.amounts),493,655,23,th.ink,{...mono,anchor:'end',width:172})+label('COST BASIS',493,683,'end'):'')
   +(v.entryPrice!=null||v.exitPrice!=null?rule(720)+label('AVG ENTRY',45,752)+label('AVG EXIT',493,752,'end')
   +text(price(v.entryPrice,state.amounts),45,786,23,th.ink,{...mono,width:215})
   +text(price(v.exitPrice,state.amounts),493,786,23,th.ink,{...mono,anchor:'end',width:215}):'')
   +rule(809)+text([v.openedAt,v.closedAt].filter(Boolean).map(eventDate).join(' – '),45,847,16,th.ink,mono);
 }else if(art){
  // Reserve a separate engraving column and keep the original evidence layout intact.
  content=`<svg x="32" y="97" width="310" height="798" viewBox="32 97 476 798" preserveAspectRatio="xMinYMin meet">${content}</svg>`
   +engraving(art,350,273,158,362);
 }
 const badge=edition?`<rect x="365" y="27" width="143" height="25" fill="${th===bone?th.ink:'#240B0D'}" stroke="${th===bone?th.ink:'#FF5252'}"/>`+text('SPECIAL EDITION',436.5,44,12,th===bone?th.bg:'#F2EFE9',{...mono,anchor:'middle',width:132}):text(String(index+1).padStart(2,'0')+' / '+String(total).padStart(2,'0'),508,46,15,th.ink,{...mono,anchor:'end'});
 return `<svg xmlns="http://www.w3.org/2000/svg" class="story-card" viewBox="0 0 540 960" width="540" height="960" role="img" aria-labelledby="${id}-title ${id}-description"><title id="${id}-title">${esc(card.title)}</title><desc id="${id}-description">${esc(describeCard(card,wrap,state))}</desc><defs>${clips}</defs><rect width="540" height="960" fill="${th.bg}"/>${paperGrain(id+'-grain',540,960)}<rect x="12" y="12" width="516" height="936" fill="none" stroke="${th.ink}" stroke-opacity=".65"/>${text("TRENCHBOOK '26",32,47,23,th.ink,{display:true,width:150})}${text(who,258,45,14,th.ink,{...mono,anchor:'middle',width:155})}${badge}${rule(65,.52)}${content}${rule(907,.52)}${text(String(card.sourceLabel||'Solana').toUpperCase(),32,933,13,th.ink,{...mono,width:340})}${text(edition?.editionTag||'TRENCHBOOK',508,933,13,th.ink,{...mono,anchor:'end',width:130})}</svg>`;
}
