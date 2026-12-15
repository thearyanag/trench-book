import {renderScrapbookPage} from './scrapbook-pages.js';
import {renderFinale} from './finale.js';
import {describeFomoCard} from './fomo-cards.js';
import {historical,historyDescription} from './scrapbook-history.js';

const obsidian={bg:'#09090B',ink:'#F2EFE9',soft:'#9A968E',gain:'#00E878',loss:'#FF5252',panel:'#141418',tableBg:'#141418',tableInk:'#F2EFE9',accent:'#00E878'};
const bone={bg:'#F2EFE9',ink:'#09090B',soft:'#5B5750',gain:'#007A40',loss:'#C81E1E',panel:'#E7E2D8',tableBg:'#FFFFFF',tableInk:'#09090B',accent:'#09090B'};
const vermilion={bg:'#E52E2A',ink:'#09090B',soft:'#2B0707',gain:'#064E29',loss:'#C81E1E',panel:'#F2EFE9',tableBg:'#F2EFE9',tableInk:'#09090B',accent:'#09090B'};
export const THEMES={obsidian,bone,vermilion,plum:obsidian,lilac:bone,citron:obsidian};
export function surfaceFor(){return obsidian}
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
 if(historical(card.kind))return historyDescription(card);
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

export function renderCard(card,wrap,state,{index=0,total=1,bookRecap=null,chapters=null}={}){
 const th=obsidian,id='c'+(++sequence);
 const integer=n=>Number(n).toLocaleString('en-US');
 const eventDate=value=>date(value,{timeZone:wrap.period.timezone});
 const text=(value,x,y,size=18,fill=th.ink,{display=false,weight=500,anchor='start',width=0,opacity=1,motion=null,order=null,copy=true,condense=false,family=display?'Display':'Sans'}={})=>{
  const limit=width||(anchor==='end'?x-32:anchor==='middle'?2*Math.min(x-32,508-x):508-x);
  const role=motion||(display&&size>=50?'metric':y>155&&y<899?'detail':null);
  const fontSize=fitted(value,size,limit*(condense ? .98 : .96),family,display?800:weight);
  const compression=condense&&fontSize<size?`textLength="${limit*.98}" lengthAdjust="spacingAndGlyphs"`:'';
  return `<text ${copy?'':'data-copy-skip="true"'} ${role?`data-motion="${role}"`:''} ${order!==null?`data-order="${order}"`:''} ${compression} x="${x}" y="${y}" fill="${fill}" opacity="${opacity}" font-family="Trenchbook ${family}" font-style="${family==='Serif'?'italic':'normal'}" font-weight="${display?800:weight}" font-size="${condense?size:fontSize}" text-anchor="${anchor}" letter-spacing="${display?'-.45':'-.12'}">${esc(value)}</text>`;
 };
 let logoSequence=0;
 const roundImage=(imageUrl,initial,cx,cy,size=36,foreground=th.ink)=>{
  const radius=size/2,clip=id+'-logo-'+(++logoSequence);initial=String(initial||'?').toUpperCase();
  return `<g aria-hidden="true" data-motion="${size>=100?'hero':'detail'}">${size>=100?'<g data-motion="ambient" data-ambient="float">':''}<circle cx="${cx}" cy="${cy}" r="${radius}" fill="${foreground}" fill-opacity=".12"/>${text(initial,cx,cy+size*.17,size*.44,foreground,{weight:700,anchor:'middle',copy:false})}${imageUrl?`<defs><clipPath id="${clip}"><circle cx="${cx}" cy="${cy}" r="${radius}"/></clipPath></defs><g data-logo-image="true" clip-path="url(#${clip})"><rect x="${cx-radius}" y="${cy-radius}" width="${size}" height="${size}" fill="#fff"/><image href="${esc(imageUrl)}" x="${cx-radius}" y="${cy-radius}" width="${size}" height="${size}" preserveAspectRatio="xMidYMid slice"/></g>`:''}<circle cx="${cx}" cy="${cy}" r="${radius}" fill="none" stroke="${foreground}" stroke-opacity=".18" stroke-width="1.5"/>${size>=100?'</g>':''}</g>`;
 };
 const tokenLogo=(token,cx,cy,size=36,foreground=th.ink)=>roundImage(token?.logoUrl,String(token?.label||'?').replace(/^\$/,'').charAt(0),cx,cy,size,foreground);
 const helpers={id,index,total,text,integer,tokenLogo,esc,pct,duration,eventDate,money,price,
  engraving,fitted,hoursFor,thesisHeadline,bookRecap};
 if(card.kind!=='summary')return renderScrapbookPage(card,wrap,state,helpers);
 const ids=card.values?.selectedStoryIds??wrap.defaultSelection;
 const selected=chapters??wrap.cards.filter(c=>c.kind==='cover'||!ids||ids.includes(c.id));
 return renderFinale(wrap,selected,{handle:state.handle,amounts:false},helpers);
}
