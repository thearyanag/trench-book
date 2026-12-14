// Fomo-native position stories share the existing card typography and motion primitives.
export function describeFomoCard(card,wrap,state,money){
 const v=card.values,who=state.handle?wrap.profile.handle:'This trader';
 switch(card.kind){
  case'cover':return`${who}’s Fomo story. ${v.positions.toLocaleString()} returned ${wrap.historyLabel} positions closed in 2026, across ${v.tokens} tokens.`;
  case'fomo-top-five':return`${card.outcome==='loss'?'Biggest losses':'Biggest wins'} among returned closed positions: ${card.positions.map(p=>p.token.label+(state.amounts?' '+money(p.reportedPnl,true,true):'')).join(', ')}. Realized position results reported by Fomo; fetched records only.`;
  case'fomo-position':return`${card.token.label}: ${money(v.reportedPnl,state.amounts,true)} realized position result, reported by Fomo.`;
  case'fomo-repeat':case'fomo-returning':return`${card.token.label} appeared in ${v.count} closed Fomo positions in 2026.`;
  case'fomo-thesis':return`${card.token.label}: “${v.quote}”${v.showEngagement===false?'':' '+v.likes+' likes'}${state.amounts?', '+money(v.reportedPnl,true,true)+' realized position result · Fomo.':'.'}`;
  case'fomo-seasons':return`Your busiest closing month was ${new Date(v.busiest.month+'-15T12:00:00Z').toLocaleDateString('en-US',{month:'long',timeZone:'UTC'})}: ${v.busiest.positions} returned closed positions.`;
  case'fomo-people':return`Observed reciprocal follows on Fomo: ${v.profiles.map(p=>'@'+p.handle).join(', ')}. A partial public snapshot.`;
  case'fomo-audience':return`${who} has ${v.followers.toLocaleString()} followers on Fomo at this snapshot. This is a current count, not yearly growth.`;
  case'summary':return`${who}’s 2026 Fomo story: ${Number(v.positions).toLocaleString('en-US')} returned ${wrap.historyLabel} closed positions, ${Number(v.tokens).toLocaleString('en-US')} tokens${v.highlight?'; '+(v.recapAligned?'featured win ':'biggest win ')+v.highlight.token.label+' '+money(v.highlight.reportedPnl,state.amounts,true):''}${v.toughest?'; '+(v.recapAligned?'featured loss ':'toughest trade ')+v.toughest.token.label+' '+money(v.toughest.reportedPnl,state.amounts,true):''}. Position results reported by Fomo.`;
  default:return card.description;
 }
}
