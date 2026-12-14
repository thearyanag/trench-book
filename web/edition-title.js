// Public labels are a closed set. Never derive public text from user-supplied
// handles, token symbols, quotes or wallet metadata.
export function editionTitle(cards){
 if(cards.some(card=>card.factualCopy))return 'On Record';
 const hold=cards.find(c=>c.kind==='conviction');
 if(hold?.token&&hold.values?.holding_seconds_in_period>0)
  return hold.values.holding_seconds_in_period>=30*86400?'The Believer':'On Record';
 if(cards.some(c=>['fomo-repeat','fomo-returning','returning'].includes(c.kind)&&c.token))return 'The Regular';
 if(cards.some(c=>c.kind==='soulmate'&&c.token&&c.values?.active_days!=null))return 'On Record';
 return cards.some(c=>c.kind==='best-call')?'The Caller':'On Record';
}
