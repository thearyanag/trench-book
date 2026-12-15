// Only these fixed labels and captions may leave the private edition.
export const titleMottos={
 'The Lifer':'They held through the seasons.',
 'The Believer':'Good things take time.',
 'The Caller':'They put it on record.',
 'The Voice':'They posted. People listened.',
 'The Regular':'Back for another round.',
 'The Loyalist':'Same ticker, different days.',
 'The Connector':'Some familiar faces in every room.',
 'The Night Owl':'The charts stayed up late, too.',
 'The Explorer':'Always another ticker to meet.',
 'The Comeback Kid':'All the way back.',
 'On Record':'A year in the trenches.'
};

const positive=n=>typeof n==='number'&&Number.isFinite(n)&&n>0?n:0;
const count=n=>Number.isSafeInteger(n)?positive(n):0;

function nightShare(values){
 const total=count(values.transaction_count);
 const bins=values.hourly_swap_transactions;
 if(total<10||!values.timezone||!bins)return 0;
 let night=0,seen=0;
 // The saved bins were calculated in the edition's timezone, never the viewer's.
 for(const [hour,n] of Object.entries(bins)){
  if(!/^(?:[0-9]|1[0-9]|2[0-3])$/.test(hour)||count(n)!==n)return 0;
  seen+=n;
  if(Number(hour)>=22||Number(hour)<6)night+=n;
 }
 return seen===total?night/total:0;
}

// Score only selected moments and the edition's cover totals. The copy style
// (including supported fallback copy) does not change the underlying evidence.
// These are editorial weights, not a ranking of users. Cap each signal so a
// common one like token count cannot drown out a more distinctive story.
export function editionPersonality(cards,stats={}){
 let best={title:'On Record',score:0};
 function offer(title,score,card){
  if(score>best.score||score===best.score&&title<best.title)best={title,score,card};
 }
 for(const card of cards){
  const v=card.values||{};
  switch(card.kind){
   case 'cover':{
    // Never add counts across sources, which may contain the same tokens.
    const tokens=Math.max(count(stats.tokens),count(stats.fomoTokens));
    if(tokens>=10)offer('The Explorer',40+Math.min(15,tokens/5),card);
    if(stats.recoveredDrawdown===true)offer('The Comeback Kid',100,card);
    break;
   }
   case 'conviction':{
    const days=positive(v.holding_seconds_in_period)/86400;
    if(card.token&&days>=180)offer('The Lifer',95,card);
    else if(card.token&&days>=30)offer('The Believer',65+days/7,card);
    break;
   }
   case 'best-call':
    if(card.token&&positive(v.peak)>=2)offer('The Caller',58+Math.min(23,v.peak),card);
    break;
   case 'thesis':case 'fomo-thesis':
    if(card.token&&typeof v.quote==='string'&&v.quote.trim()&&count(v.likes))
     offer('The Voice',60+Math.min(20,v.likes),card);
    break;
   case 'returning':case 'fomo-returning':case 'fomo-repeat':{
    const visits=count(v.full_exit_cycles??v.count);
    if(card.token&&visits>=2)offer('The Regular',55+Math.min(24,visits*2),card);
    break;
   }
   case 'soulmate':
    if(card.token&&count(v.active_days)>=5)offer('The Loyalist',55+Math.min(27,v.active_days),card);
    break;
   case 'reciprocal':case 'fomo-people':
    if(count(v.observedCount)>=5)offer('The Connector',60+Math.min(24,v.observedCount/2),card);
    break;
   case 'hours':{
    const share=nightShare(v);
    if(share>=.6)offer('The Night Owl',40+share*45,card);
    break;
   }
  }
 }
 return best;
}

export function editionTitle(cards,stats){
 return editionPersonality(cards,stats).title;
}
