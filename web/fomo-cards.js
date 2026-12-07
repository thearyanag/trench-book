// Fomo-native position stories share the existing card typography and motion primitives.
export function describeFomoCard(card,wrap,state,money){
 const v=card.values,who=state.handle?wrap.profile.handle:'This trader';
 switch(card.kind){
  case'cover':return`${who}’s Fomo story. ${v.positions.toLocaleString()} returned ${wrap.historyLabel} positions closed in 2026, across ${v.tokens} tokens.`;
  case'fomo-top-five':return`${card.outcome==='loss'?'Biggest losses':'Biggest wins'} among returned closed positions: ${card.positions.map(p=>p.token.label+(state.amounts?' '+money(p.reportedPnl,true,true):'')).join(', ')}. Realized position results reported by Fomo; fetched records only.`;
  case'fomo-position':return`${card.token.label}: ${money(v.reportedPnl,state.amounts,true)} realized position result, reported by Fomo.`;
  case'fomo-repeat':return`${card.token.label} appeared in ${v.count} closed Fomo positions in 2026.`;
  case'fomo-thesis':return`${card.token.label}: “${v.quote}”${v.showEngagement===false?'':' '+v.likes+' likes'}${state.amounts?', '+money(v.reportedPnl,true,true)+' realized position result · Fomo.':'.'}`;
  case'fomo-seasons':return`Your busiest closing month was ${new Date(v.busiest.month+'-15T12:00:00Z').toLocaleDateString('en-US',{month:'long',timeZone:'UTC'})}: ${v.busiest.positions} returned closed positions.`;
  case'fomo-people':return`Observed reciprocal follows on Fomo: ${v.profiles.map(p=>'@'+p.handle).join(', ')}. A partial public snapshot.`;
  case'fomo-audience':return`${who} has ${v.followers.toLocaleString()} followers on Fomo at this snapshot. This is a current count, not yearly growth.`;
  case'summary':return`${who}’s 2026 Fomo story: ${v.positions.toLocaleString()} returned ${wrap.historyLabel} closed positions, ${v.tokens} tokens${v.highlight?'; '+(v.recapAligned?'featured win ':'biggest win ')+v.highlight.token.label+' '+money(v.highlight.reportedPnl,state.amounts,true):''}${v.toughest?'; '+(v.recapAligned?'featured loss ':'toughest trade ')+v.toughest.token.label+' '+money(v.toughest.reportedPnl,state.amounts,true):''}. Position results reported by Fomo.`;
  default:return card.description;
 }
}

export function fomoContent(card,wrap,state,h){
 const {text,head,posterHead,label,rule,note,tokenLogo,tokenPill,profileAvatar,money,price,pct,date,th}=h,v=card.values;
 const integer=n=>Number(n).toLocaleString('en-US');
 const day=s=>date(s,{timeZone:wrap.period.timezone});
 const positionLabel=wrap.historyLabel==='spot'?'Spot positions closed':wrap.historyLabel+' positions closed';
 const own={handle:wrap.profile.handle.slice(1),avatarUrl:state.handle?wrap.profile.avatarUrl:null};
 const owner=(cx,cy,size)=>profileAvatar(state.handle?own:{handle:'?',avatarUrl:null},cx,cy,size);
 const tone=value=>value==null||!Number.isFinite(Number(value))?th.soft:Number(value)<0?th.loss:Number(value)>0?th.gain:th.ink;
 let out='';
 switch(card.kind){
  case'fomo-top-five':{
   const height=44+card.positions.length*72,bottom=364+height;
   const mono={family:'Mono'};
   out=posterHead(card.outcome==='loss'?['THE','TUITION.']:['THE','WINNERS.'],188,126,{leading:.86})
    +`<rect x="32" y="364" width="476" height="${height}" fill="#F2EFE9" stroke="${th.tableInk}" stroke-width="1.5"/>`
    +`<path d="M84 364V${bottom}M292 364V${bottom}" stroke="${th.tableInk}" stroke-opacity=".68"/>`
    +text('TOKEN',100,392,15,th.tableInk,mono)+text('REALIZED P&L',494,392,15,th.tableInk,{...mono,anchor:'end',width:186});
   card.positions.forEach((p,i)=>{
    const y=408+i*72;
    out+=`<g data-motion="row" data-order="${i}"><path d="M32 ${y}H508" stroke="${th.tableInk}" stroke-opacity=".55"/>`
     +text(String(i+1).padStart(2,'0'),58,y+43,21,th.tableInk,{...mono,anchor:'middle',width:43})
     +(p.token.logoUrl?tokenLogo(p.token,110,y+36,33):'')
     +text(p.token.label,p.token.logoUrl?134:100,y+45,30,th.tableInk,{display:true,width:p.token.logoUrl?145:179})
     +text(money(p.reportedPnl,state.amounts,true),494,y+44,25,tone(p.reportedPnl),{...mono,anchor:'end',width:189})+'</g>';
   });
   if(card.outcome==='loss')out+=`<rect x="32" y="796" width="476" height="78" fill="${th.ink}"/>`+text('PAID IN FULL.',270,857,64,'#F2EFE9',{display:true,condense:true,anchor:'middle',width:440});
   break;
  }
  case'fomo-position':
   out=head(Number(v.reportedPnl)<0?['PAID THE','TUITION.']:['THIS ONE','PRINTED.'],205,68)+tokenPill(card.token,32,355,228);
   if(th.bg==='#E52E2A')out+=`<rect x="22" y="416" width="496" height="470" fill="${th.panel}" stroke="${th.ink}"/>`;
   out+=text(money(v.reportedPnl,state.amounts,true),32,516,84,tone(v.reportedPnl),{display:true,width:460})+label('Realized P&L · Fomo',34,566);
   if(v.returnRatio!=null)out+=text(pct(v.returnRatio),32,657,72,tone(v.returnRatio),{display:true,width:255})+label('on Fomo’s cost basis',34,690);
   if(v.basis!=null)out+=label('Fomo cost basis',316,617)+text(money(v.basis,state.amounts),316,655,27,th.ink,{weight:650,width:192});
   if(v.entryPrice!=null||v.exitPrice!=null)out+=rule(730)+label('Average entry',32,772)+label('Average exit',508,772,'end')+text(price(v.entryPrice,state.amounts),32,807,26,th.ink,{weight:650,width:220})+text(price(v.exitPrice,state.amounts),508,807,26,v.entryPrice!=null&&v.exitPrice!=null?tone(Number(v.exitPrice)-Number(v.entryPrice)):th.ink,{weight:650,anchor:'end',width:220});
   out+=note([day(v.openedAt)+' – '+day(v.closedAt)+' · '+card.token.network],858);break;
  case'fomo-repeat':
   out=head(['BACK FOR','MORE.'],205,68)+tokenPill(card.token,32,355,210)+text(v.count,32,525,138,th.ink,{display:true})+label('closed Fomo positions',34,574);
   v.episodes.forEach((p,i)=>{const y=633+i*69;out+=`<g data-motion="row" data-order="${i}">`+text('Opened · '+day(p.openedAt),32,y,18,th.soft)+text('Closed · '+day(p.closedAt),508,y,18,th.ink,{anchor:'end'})+rule(y+24)+'</g>'});out+=note(['Closed positions · Fomo'],866);break;
  case'fomo-seasons':{
   out=head(['MORE THAN','ONE ERA.'],205,68)+text(new Date(v.busiest.month+'-15T12:00:00Z').toLocaleDateString('en-US',{month:'long',timeZone:'UTC'}).toUpperCase(),32,436,75,th.ink,{display:true,width:475})+label('Your busiest month for closing positions',34,475);
   const max=Math.max(1,...v.months.map(m=>m.positions)),bw=29,gap=(476-v.months.length*bw)/Math.max(1,v.months.length-1);
   v.months.forEach((m,i)=>{const x=32+i*(bw+gap),height=Math.max(2,m.positions/max*189);out+=`<rect data-motion="bar" data-axis="y" data-order="${i}" x="${x}" y="${738-height}" width="${bw}" height="${height}" rx="3" fill="${th.ink}" fill-opacity="${m.month===v.busiest.month?1:.4}"/>`+text(m.month.slice(5),x+bw/2,768,13,th.soft,{anchor:'middle'})});
   out+=text(v.busiest.positions,32,844,58,th.ink,{display:true})+label('positions closed in that month',140,840);break;
  }
  case'fomo-people':
   out=head(['IN YOUR','ORBIT.'],205,68);
   if(v.profiles.length===1){const p=v.profiles[0];out+=profileAvatar(p,270,488,148)+text('@'+p.handle,270,616,43,th.ink,{weight:650,anchor:'middle',width:470})+text('You follow each other on Fomo.',270,663,22,th.soft,{anchor:'middle',width:470})+rule(722)+note(['A familiar face in your Fomo story.'],777)}
   else v.profiles.slice(0,4).forEach((p,i)=>{const y=355+i*113;out+=`<g data-motion="row" data-order="${i}">`+profileAvatar(p,66,y+30,59)+text('@'+p.handle,113,y+30,28,th.ink,{weight:650,width:390})+label('You follow each other',113,y+58)+'</g>'});
   out+=note(['Observed reciprocal follows · Fomo'],865);break;
  case'fomo-audience':
   out=head(['WATCHING','THE TAPE.'],205,68)+owner(80,420,96)+text(state.handle?wrap.profile.handle:'Your Fomo profile',146,429,28,th.ink,{weight:650,width:358})+text(integer(v.followers),32,607,118,th.ink,{display:true,width:476})+label('followers on Fomo today',34,647)+rule(699);
   if(v.rank)out+=text('TOP '+v.rank,32,790,65,th.ink,{display:true,width:260})+label('all-time Fomo badge',34,825);
   out+=text(v.following,358,790,65,th.ink,{display:true,width:150})+label('following',360,825)+note(['Your audience on '+day(v.observedAt)+'.'],869);break;
  case'summary':
   out=head(['2026','ON','RECORD.'],205,73)+text('Closed positions on record.',34,416,23,th.soft,{width:470})+text(integer(v.positions),32,525,88,th.ink,{display:true,width:285})+label(positionLabel,34,558)+text(v.tokens,350,525,83,th.ink,{display:true,width:157})+label('tokens',352,558)+rule(601);
   [{position:v.highlight,label:v.recapAligned?'Featured win':'Biggest win',y:654},{position:v.toughest,label:v.recapAligned?'Featured loss':'Toughest trade',y:752}].forEach(({position:p,label:title,y})=>{if(p)out+=tokenLogo(p.token,56,y-4,45)+text(p.token.label,91,y-5,30,th.ink,{display:true,width:175})+label(title,93,y+21)+text(money(p.reportedPnl,state.amounts,true),508,y,42,tone(p.reportedPnl),{display:true,anchor:'end',width:234})});
   out+=note([v.socialBadgeLabel||'Position results reported by Fomo.'],866);break;
 }
 return out;
}
