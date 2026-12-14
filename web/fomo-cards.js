import {hasNumber} from './finale.js';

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

export function fomoContent(card,wrap,state,h){
 const {text,head,posterHead,ledgerHead,label,rule,note,tokenLogo,tokenPill,profileAvatar,money,price,pct,date,th,
  mono,integer,panel,dividers,statsPanel,mutualDirectory,repeatLedger}=h,v=card.values;
 const day=s=>date(s,{timeZone:wrap.period.timezone});
 const own={handle:wrap.profile.handle.slice(1),avatarUrl:state.handle?wrap.profile.avatarUrl:null};
 const owner=(cx,cy,size)=>profileAvatar(state.handle?own:{handle:'?',avatarUrl:null},cx,cy,size);
 const tone=value=>value==null||!Number.isFinite(Number(value))?th.soft:Number(value)<0?th.loss:Number(value)>0?th.gain:th.ink;
 let out='';
 switch(card.kind){
  case'fomo-top-five':{
   const height=44+card.positions.length*72,bottom=364+height;
   out=posterHead(card.outcome==='loss'?['THE','TUITION.']:['THE','WINNERS.'],188,126,{leading:.86})
    +`<rect x="32" y="364" width="476" height="${height}" fill="#F2EFE9" stroke="${th.tableInk}" stroke-width="1.5"/>`
    +`<path d="M84 364V${bottom}M292 364V${bottom}" stroke="${th.tableInk}" stroke-opacity=".68"/>`
    +text('TOKEN',100,392,15,th.tableInk,mono)+text(state.amounts?'REALIZED P&L':'FOMO RETURN',494,392,15,th.tableInk,{...mono,anchor:'end',width:186});
   card.positions.forEach((p,i)=>{
    const y=408+i*72;
    out+=`<g data-motion="row" data-order="${i}"><path d="M32 ${y}H508" stroke="${th.tableInk}" stroke-opacity=".55"/>`
     +text(String(i+1).padStart(2,'0'),58,y+43,21,th.tableInk,{...mono,anchor:'middle',width:43})
     +(p.token.logoUrl?tokenLogo(p.token,110,y+36,33):'')
     +text(p.token.label,p.token.logoUrl?134:100,y+45,30,th.tableInk,{display:true,width:p.token.logoUrl?145:179})
     +text(state.amounts?money(p.reportedPnl,true,true):hasNumber(p.returnRatio)?pct(p.returnRatio):'—',494,y+44,25,tone(p.reportedPnl),{...mono,anchor:'end',width:189})+'</g>';
   });
   if(card.outcome==='loss')out+=`<rect x="32" y="796" width="476" height="78" fill="${th.ink}"/>`+text(card.factualCopy?'ON RECORD.':'PAID IN FULL.',270,857,64,'#F2EFE9',{display:true,condense:true,anchor:'middle',width:440});
   break;
  }
  case'fomo-position':
   out=head(Number(v.reportedPnl)<0?['PAID THE','TUITION.']:['THIS ONE','PRINTED.'],205,68)+tokenPill(card.token,32,355,228);
   if(th.bg==='#E52E2A')out+=`<rect x="22" y="416" width="496" height="470" fill="${th.panel}" stroke="${th.ink}"/>`;
   if(!state.amounts){
    const value=hasNumber(v.returnRatio)?pct(v.returnRatio):Number(v.reportedPnl)>0?'GAIN':Number(v.reportedPnl)<0?'LOSS':'ON RECORD';
    out+=text(value,46,550,100,tone(v.reportedPnl),{display:true,width:445})
     +label(hasNumber(v.returnRatio)?'RETURN · FOMO':'REALIZED RESULT · FOMO',47,588)
     +rule(640)+label('OPENED',47,687)+label('CLOSED',493,687,'end')
     +text(day(v.openedAt),46,759,58,th.ink,{display:true,width:207})
     +text(day(v.closedAt),494,759,58,th.ink,{display:true,anchor:'end',width:207})
     +rule(804)+label(card.token.network||'FOMO',47,851);
    break;
   }
   out+=text(money(v.reportedPnl,state.amounts,true),32,516,84,tone(v.reportedPnl),{display:true,width:460})+label('Realized P&L · Fomo',34,566);
   if(v.returnRatio!=null)out+=text(pct(v.returnRatio),32,657,72,tone(v.returnRatio),{display:true,width:255})+label('on Fomo’s cost basis',34,690);
   if(v.basis!=null)out+=label('Fomo cost basis',316,617)+text(money(v.basis,state.amounts),316,655,27,th.ink,{weight:650,width:192});
   if(v.entryPrice!=null||v.exitPrice!=null)out+=rule(730)+label('Average entry',32,772)+label('Average exit',508,772,'end')+text(price(v.entryPrice,state.amounts),32,807,26,th.ink,{weight:650,width:220})+text(price(v.exitPrice,state.amounts),508,807,26,v.entryPrice!=null&&v.exitPrice!=null?tone(Number(v.exitPrice)-Number(v.entryPrice)):th.ink,{weight:650,anchor:'end',width:220});
   out+=note([day(v.openedAt)+' – '+day(v.closedAt)+' · '+card.token.network],858);break;
  case'fomo-repeat':case'fomo-returning':return repeatLedger(true);
  case'fomo-seasons':{
   const monthName=(month,style)=>new Date(month+'-15T12:00:00Z').toLocaleDateString('en-US',{month:style,timeZone:'UTC'}).toUpperCase();
   const year=v.busiest.month.slice(0,4),singleYear=v.months.every(m=>m.month.startsWith(year+'-'));
   const byMonth=new Map(v.months.map(m=>[m.month,m.positions]));
   const months=singleYear?Array.from({length:12},(_,i)=>{
    const month=year+'-'+String(i+1).padStart(2,'0');
    return {month,positions:byMonth.get(month)||0};
   }):v.months;
   const peak=integer(v.busiest.positions),secondary=Math.max(0,...months.filter(m=>m.month!==v.busiest.month).map(m=>m.positions));
   const active=months.filter(m=>m.positions>0).length;
   const total=v.positions??months.reduce((sum,m)=>sum+Number(m.positions),0);
   const share=total?Number(v.busiest.positions/total).toLocaleString('en-US',{style:'percent',maximumFractionDigits:1}):'0%';
   const banner=`${monthName(v.busiest.month,'long')}${singleYear?'':' '+year}`;
   out=ledgerHead(['MORE THAN','ONE ERA.'],174,114)
    +statsPanel([[banner,'PEAK CLOSING MONTH',th.gain],[peak,'POSITIONS']],316,136,326,78)
    +panel(476,312,th.panel,.35)
    +text('MONTHLY CLOSED POSITIONS'+(singleYear?' · '+year:''),48,508,15,th.ink,{...mono,width:326})
    +`<rect x="385" y="489" width="107" height="27" fill="none" stroke="${th.gain}" stroke-opacity=".7"/>`
    +text('PEAK: '+peak,438.5,507,13,th.gain,{...mono,anchor:'middle',width:95})
    +dividers('M48 555H492M48 618H492M48 681H492',.12)+dividers('M48 744H492',.55);
   const step=444/months.length,bw=step*.72;
   months.forEach(({month,positions},i)=>{
    const high=month===v.busiest.month,cx=48+(i+.5)*step;
    const height=positions?Math.max(3,positions/Math.max(1,v.busiest.positions)*181):1;
    const opacity=high ? 1 : !positions ? .23 : positions===secondary ? .72 : .42;
    out+=`<rect data-motion="bar" data-axis="y" data-order="${i}" x="${cx-bw/2}" y="${744-height}" width="${bw}" height="${height}" fill="${high?th.gain:th.ink}" fill-opacity="${opacity}"/>`;
    if(high)out+=text(peak,cx,733-height,15,th.gain,{...mono,anchor:'middle',width:step});
    if(singleYear||i%Math.ceil(months.length/12)===0)out+=text(monthName(month,'short'),cx,768,13,high?th.gain:th.ink,{...mono,anchor:'middle',width:step});
   });
   out+=rule(814,.55)
    +text(`${integer(active)} ACTIVE MONTH${active===1?'':'S'}`,32,855,17,th.ink,{...mono,width:200})
    +text(`${share} CLOSED IN ${banner}`,508,855,17,th.ink,{...mono,anchor:'end',width:270});
   break;
  }
  case'fomo-people':return mutualDirectory(true);
  case'fomo-audience':{
   const following=[v.following==null?'—':integer(v.following),'FOLLOWING'];
   const audience=v.rank?[[`TOP ${integer(v.rank)}`,'ALL-TIME FOMO BADGE'],following]:[following];
   out=head(['WATCHING','THE TAPE.'],175,80)+owner(80,409,96)
    +text(state.handle?wrap.profile.handle:'Your Fomo profile',146,420,28,th.ink,{weight:650,width:358})
    +text(integer(v.followers),32,607,118,th.ink,{display:true,width:476})
    +text('FOLLOWERS ON FOMO TODAY',34,648,17,th.ink,mono)
    +statsPanel(audience,688,143,270,72)+note(['Your audience on '+day(v.observedAt)+'.'],869);
   break;
  }

 }
 return out;
}
