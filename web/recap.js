export function personalRecapStories(cards){
 const stories=[],call=cards.find(c=>c.kind==='best-call');
 if(call)stories.push({cardId:call.id,label:call.recapLabel||'Best public call',type:'multiple',value:call.values.peak,token:call.token,source:'Pump · historical peak'});
 const fomo=cards.find(c=>['fomo-thesis','thesis'].includes(c.kind)&&c.values.reportedPnl!=null);
 if(fomo)stories.push({cardId:fomo.id,label:'Fomo thesis',type:'money',value:fomo.values.reportedPnl,token:fomo.token,source:'Fomo · reported result'});
 for(const [kind,label,field,type] of [['soulmate','Token soulmate','swap_transactions','count'],['conviction','Longest hold','holding_seconds_in_period','duration'],['breakthrough','Wallet highlight','realized_pnl_usd_gross','money']]){
  const card=cards.find(c=>c.kind===kind);
  if(card&&stories.length<2)stories.push({cardId:card.id,label,type,value:card.values[field],token:card.token,source:(card.walletLabel||'Pump wallet')+(type==='money'?' · before fees':'')});
 }
 return stories.slice(0,2);
}
function factualRecapStories(cards){
 const rows=cards.flatMap(card=>{
  const positions=card.kind==='fomo-position'?[card.values]:card.storyPosition?[card.storyPosition]:card.kind==='fomo-top-five'?card.positions:[];
  return (positions||[]).filter(p=>Number.isFinite(Number(p.reportedPnl))).map(position=>({card,position}));
 });
 const stories=[];
 for(const loss of [false,true]){
  const pool=rows.filter(({position})=>(Number(position.reportedPnl)<0)===loss).sort((a,b)=>Math.abs(Number(b.position.reportedPnl))-Math.abs(Number(a.position.reportedPnl)));
  if(pool.length){const {card,position}=pool[0];stories.push({cardId:card.id,label:loss?'A tougher chapter':'Fomo highlight',type:'money',value:position.reportedPnl,token:position.token,source:'Fomo · reported result'});}
 }
 for(const story of personalRecapStories(cards))if(stories.length<2&&!stories.some(s=>s.cardId===story.cardId))stories.push(story);
 return stories;
}
// Keep edited recaps aligned when the reader changes Choose moments.
export function recapSelection(cards){
 const summary=cards.find(c=>c.id==='summary');
 if(!summary?.values.recapAligned)return cards;
 const moments=cards.filter(c=>!['cover','summary'].includes(c.id));
 if(summary.personalRecap){
  const stories=moments.every(c=>c.factualCopy)?factualRecapStories(moments):personalRecapStories(moments),people=moments.find(c=>['fomo-people','reciprocal'].includes(c.kind));
  const values={...summary.values,stories,selectedStoryIds:moments.map(c=>c.id),socialNote:people?`${people.values.observedCount} observed reciprocal follows`:null};
  const receipts=moments.filter(c=>stories.some(s=>s.cardId===c.id)).flatMap(c=>c.receipts||[]);
  return cards.map(c=>c.id==='summary'?{...c,values,receipts,tokens:stories.map(s=>s.token).filter(Boolean)}:c);
 }
 const positions=new Map();
 for(const card of moments){
  const rows=card.kind==='fomo-position'?[card.values]:card.storyPosition?[card.storyPosition]:card.kind==='fomo-top-five'?card.positions:[];
  for(const p of rows||[])if(Number.isFinite(Number(p.reportedPnl)))positions.set(p.id,p);
 }
 const values=[...positions.values()],gains=values.filter(p=>Number(p.reportedPnl)>0),losses=values.filter(p=>Number(p.reportedPnl)<0);
 const audience=moments.find(c=>c.kind==='fomo-audience'&&c.values.rank);
 const v={...summary.values,highlight:gains.sort((a,b)=>Number(b.reportedPnl)-Number(a.reportedPnl))[0]||null,
  toughest:losses.sort((a,b)=>Number(a.reportedPnl)-Number(b.reportedPnl))[0]||null,
  selectedStoryIds:moments.map(c=>c.id),socialBadgeLabel:audience?`Top ${audience.values.rank} all-time Fomo badge`:null};
 const receipts=[v.highlight,v.toughest].filter(Boolean).map(p=>({url:p.url,label:p.token.label,at:p.closedAt}));
 return cards.map(c=>c.id==='summary'?{...c,values:v,receipts}:c);
}
