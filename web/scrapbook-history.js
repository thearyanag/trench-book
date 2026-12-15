import {tilted,mark,green,paper,carbon,red} from './scrapbook.js';

const headings={
 'before-graduation':['BEFORE','GRADUATION.'],
 'early-still-here':['EARLY.','STILL HERE.'],
 'packed-house':['PACKED','HOUSE.'],
 'where-did-they-go':['WHERE DID','THEY GO?'],
 collection:['THE','COLLECTION.']
};
export const historical=kind=>Object.hasOwn(headings,kind);

export function elapsed(seconds){
 const n=Math.abs(seconds);
 return [[86400,'d'],[3600,'h'],[60,'m'],[1,'s']].map(([unit,suffix],i,units)=>{
  const part=Math.floor((i?n%units[i-1][0]:n)/unit);
  return part?part+suffix:'';
 }).filter(Boolean).slice(0,2).join(' ');
}

export function historyDescription({kind,values:v,token}){
 const entry=v.source==='Fomo'?'Fomo position opened':'wallet buy';
 switch(kind){
  case 'collection':return `${v.distinct} distinct Solana tokens. ${v.once} once, ${v.repeat} more than once.`;
  case 'packed-house':return `${v.before.wallets} wallets traded in this ${token.label} pool in the minute before your ${entry}.`;
  case 'where-did-they-go':return `${token.label} pool activity. ${v.before.wallets} wallets in five minutes, ${v.after.wallets} in the same window 30 days later.`;
  default:return `${token.label} · ${entry} ${elapsed(v.offsetSeconds)} ${v.offsetSeconds<0?'before':'after'} graduation.`+(v.openAt?` Still open after ${v.daysOpen} days at the snapshot.`:'');
 }
}

export function historyPage(card,wrap,state,p,{integer,eventDate,tokenLogo}){
 const {kind,values:v,token}=card;
 const {heading,display,italic,mono,line,tape,sticker,ticket,stats}=p;
 const headline=card.editorialHeadline||headings[kind];
 const entry=v.source==='Fomo'?'Fomo entry':'wallet buy';
 const day=at=>eventDate(at).toUpperCase();
 const mast=heading(headline,88,275,470,122);
 const badge=(y,width)=>sticker(token.label,41,y,width,64,green,-5)
  +tokenLogo(token,41+width+45,y+25,56);
 switch(kind){
  case 'before-graduation':{
   const clock=at=>new Date(at).toISOString().slice(11,19);
   const row=(label,at,y)=>mono(label,65,y,184,18,carbon)+mono(at.slice(5,10)+' · '+clock(at),478,y,225,19,carbon,'end');
   return mast+badge(324,280)+mark('star',423,314,68,72,red,11)
    +display(elapsed(v.offsetSeconds),32,555,164,467)
    +italic('before the token graduated.',38,611,50,459)
    +ticket(mono('CLASS RECORD  /  UTC',66,711,370,18,carbon)+line(65,728,408,carbon)
      +row(entry.toUpperCase(),v.entryAt,766)+row('GRADUATION',v.graduatedAt,818),43,661,455,199,3);
  }
  case 'early-still-here':{
   const photo=state.handle&&wrap.profile.avatarUrl?
    p.print(wrap.profile,309,321,179,212,7,0,wrap.profile.handle):p.eye(300,356,191,143,7);
   return mast+sticker(token.label,43,345,235,68,green,-5)+photo
    +(token.logoUrl?tokenLogo(token,272,327,57):'')
    +mono(day(v.entryAt)+' — '+day(v.openAt),40,462,235,19)+mono(entry.toUpperCase(),40,496,224,17)
    +mark('curl',179,518,108,55,paper,8)+mark('star',438,542,50,48,red,-14)
    +display(integer(v.daysOpen),32,742,220,320)+display('DAYS',v.daysOpen<100?425:503,740,73,128,green,'end')
    +mono('STILL OPEN  ·  '+day(v.openAt),38,787,466,19)
    +italic(`In ${elapsed(v.offsetSeconds)} ${v.offsetSeconds<0?'before':'after'} graduation.`,37,856,49,467);
  }
  case 'packed-house':
   return heading(headline,88,300,314,142)+p.eye(368,123,136,101,10)+mark('star',419,247,59,58,green,9)
    +badge(319,328)+display(integer(v.before.wallets),30,582,239,395)
    +mark('rays',405,408,82,70,red,13)+mono('DISTINCT WALLETS IN ONE MINUTE',39,622,470,22)
    +italic('Just before your '+entry+'.',36,680,43,466)+line(36,716,470)
    +stats([[integer(v.before.trades),'POOL TRADES'],[day(v.entryAt),'SOLANA POOL',green]],742);
  case 'where-did-they-go':{
   const graph=p.graphPaper(45,422,450,292)+mono('UNIQUE WALLETS   /   5 MIN',68,465,400,20,carbon)+line(67,480,402,carbon,.6)
    +display(integer(v.before.wallets),65,594,122,165,carbon)+display(integer(v.after.wallets),468,594,122,135,carbon,'end')
    +mark('arrow',239,522,88,53,red,-20)
    +mono(day(v.entryAt),71,630,145,22,carbon)+mono(day(v.after.toExclusive),468,630,145,22,carbon,'end')
    +`<rect x="70" y="653" height="26" width="195" fill="${carbon}"/><rect x="320" y="653" height="26" width="${195*v.after.wallets/v.before.wallets}" fill="${red}"/>`;
   return mast+tokenLogo(token,70,332,62)+display(token.label,115,359,73,287)
    +mark('underline',117,364,242,15,red,-3)+mark('star',422,298,68,67,red,-8)
    +tilted(graph+tape(196,406,137,5),-3,270,566)
    +italic('Five minutes before your '+entry+'.',40,798,41,461)
    +italic('Same pool, same window, 30 days later.',40,850,41,462);
  }
  case 'collection':{
   const list=mono(v.source==='Fomo'?'FOMO POSITION OPENINGS':'WALLET BUYS',69,714,402,18,carbon)+line(68,732,405,carbon)
    +display(integer(v.once),69,813,86,155,carbon)+display(integer(v.repeat),318,813,86,142,carbon)
    +mono('JUST ONCE',73,847,186,18,carbon)+mono('MORE THAN ONCE',310,847,167,18,carbon)+mark('circle',299,748,171,80,red,-10);
   return mast+mark('crown',374,81,99,65,red,9)+display(integer(v.distinct),31,505,248,445,green)
    +mono('DISTINCT SOLANA TOKENS',40,554,460,23)
    +italic('How many got a second date?',37,620,47,456)+ticket(list,45,665,450,205,2);
  }
 }
}
