// Reusable cut paper, printed photos and pen marks for the reader and both exports.
// Keep every rotation on an outer group so a reveal never replaces its transform.
export const paper='#f3ebdb', carbon='#121212', green='#00ee85', red='#ff4439';
export const positiveInk='#006a38', negativeInk='#b92422';
const art='/assets/art/scrapbook/';
const inkPaths={
 star:'M9 89 L50 3 L72 97 L1 31 L98 47 L9 89 L36 31',
 crown:'M6 78 L2 29 L35 58 L54 6 L66 57 L99 21 L85 87 L6 78 M5 93 L87 99',
 rays:'M7 71 L36 95 M40 14 L55 68 M87 6 L79 58',
 cross:'M6 7 L95 89 M76 5 L16 94',
 underline:'M0 73 Q43 2 99 38 Q64 20 4 91 Q31 26 72 23',
 circle:'M76 8 C42 -15 -8 29 3 70 C17 111 79 102 94 62 C118 1 37 -12 12 30 Q-2 46 5 70',
 arrow:'M0 0 Q16 79 98 91 L76 64 M98 91 L60 99',
 curl:'M2 0 C0 45 69 52 44 20 C24 -4 9 73 98 82 L77 62 M98 82 L75 98',
 tick:'M4 59 L32 94 L96 3',
};
export const tilted=(markup,angle,cx,cy)=>`<g transform="rotate(${angle} ${cx} ${cy})">${markup}</g>`;
export const reveal=(role,markup,order=0)=>`<g data-motion="${role}" data-order="${order}">${markup}</g>`;
export function mark(name,x,y,w,h,color=red,angle=0,order=0){
 const path=`<g transform="translate(${x} ${y}) scale(${w/100} ${h/100})">
 <path data-motion="pencil" data-order="${order}" pathLength="1" d="${inkPaths[name]}" fill="none" stroke="${color}" stroke-width="3" vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round"/></g>`;
 return tilted(path,angle,x+w/2,y+h/2);
}

// Never use Math.random or the SVG namespace id for placement. A saved page must
// look the same in a different chapter order, in a screenshot and in an MP4.
function generator(key){
 let seed=2166136261;
 for(const char of key)seed=Math.imul(seed^char.charCodeAt(0),16777619);
 return ()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
}
function tornEdge(x,y,w,h,depth,random){
 const points=[];
 function edge(ax,ay,bx,by){
  const count=Math.ceil(Math.hypot(bx-ax,by-ay)/3);
  for(let i=0;i<count;i++){
   const offset=depth*(random()-.5+Math.sin(i*.36)*.33);
   points.push([Math.round(ax+(bx-ax)*i/count+(ay===by?0:offset)),Math.round(ay+(by-ay)*i/count+(ax===bx?0:offset))]);
  }
 }
 edge(x,y,x+w,y);edge(x+w,y,x+w,y+h);edge(x+w,y+h,x,y+h);edge(x,y+h,x,y);
 return 'M'+points.join(' ')+'Z';
}

export function scrapbook(wrap,kind,{id,text,esc,index,total}){
 const random=generator([wrap.profile.handle,wrap.period.label,kind].join('/'));
 const tilt=()=>random()>.5?1:-1;
 const variant=tilt();
 let serial=0;
 const display=(s,x,y,size,width,color=paper,anchor='start',motion=null)=>
  text(s,x,y,size,color,{display:true,width,anchor,motion,condense:true});
 const mono=(s,x,y,width,size=16,color=paper,anchor='start')=>
  text(s,x,y,size,color,{family:'Mono',width,anchor});
 const italic=(s,x,y,size,width,color=paper,anchor='start')=>
  text(s,x,y,size,color,{family:'Serif',width,anchor});
 const line=(x,y,w,color=paper,opacity=.7)=>`<path d="M${x} ${y}h${w}" stroke="${color}" stroke-opacity="${opacity}"/>`;
 function scrap(x,y,w,h,color=paper,depth=4){
  const edge=tornEdge(x,y,w,h,depth,random);
  return `<path d="${edge}" fill="${color}" stroke="${paper}" stroke-opacity=".32"/>
   <path d="${edge}" fill="url(#${id}-fiber)" opacity=".17"/>`;
 }
 function tape(x,y,w,angle,order=0){
  return tilted(reveal('tape',`<image aria-hidden="true" href="${art}tape.webp" x="${x}" y="${y-w*.1}" width="${w}" height="${w*.45}" preserveAspectRatio="none" opacity=".9"/>`,order),angle,x+w/2,y+w*.125);
 }
 function sticker(label,x,y,w,h,color,angle){
  return tilted(reveal('stamp',scrap(x,y,w,h,color,6)+display(label,x+w/2,y+h*.81,h*.8,w-20,carbon,'middle')),angle,x+w/2,y+h/2);
 }
 function picture(person,x,y,w,h){
  const ref=person?.avatarUrl,clip=`${id}-photo-${++serial}`;
  const initials=Array.from(String(person?.handle||'').replace(/^@/,'')).slice(0,2).join('').toUpperCase();
  const fallback=`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#2a2b2b"/>`
   +text(initials||'’26',x+w/2,y+h*.65,w*.42,paper,{display:true,anchor:'middle',width:w*.85,copy:false});
  if(!ref?.startsWith('/assets/profiles/'))return fallback;
  return fallback+`<g data-logo-image="true">
   <defs><clipPath id="${clip}"><rect x="${x}" y="${y}" width="${w}" height="${h}"/></clipPath></defs>
   <image aria-hidden="true" x="${x}" y="${y}" width="${w}" height="${h}" href="${esc(ref)}" preserveAspectRatio="xMidYMid slice" filter="url(#${id}-silver)" clip-path="url(#${clip})"/>
   <rect x="${x}" y="${y}" width="${w}" height="${h}" fill="url(#${id}-dots)" opacity=".28"/>
  </g>`;
 }
 function print(person,x,y,w,h,angle,order,caption){
  const content=scrap(x,y,w,h,paper,2.3)+picture(person,x+8,y+8,w-16,h-52)
   +display(caption,x+w/2,y+h-14,30,w-20,carbon,'middle');
  return tilted(reveal('print',content,order)+tape(x+w*.25,y-13,w*.5,tilt()*6,order),angle,x+w/2,y+h/2);
 }
 function title(lines,y,size,width){
  return lines.map((s,i)=>text(s.toUpperCase(),31,y+i*.86*size,size,paper,
   {display:true,condense:true,width,motion:'headline',order:i})).join('');
 }
 // Fit a variable editorial headline into a reserved part of the page.
 function heading(lines,top,bottom,width=470,maxSize=140){
  const size=Math.min(maxSize,(bottom-top)/(.72+.86*(lines.length-1)));
  return title(lines,top+size*.7,size,width);
 }
 function ticket(content,x,y,w,h,angle,color=paper){
  const sheet=reveal('receipt',scrap(x,y,w,h,color,5));
  return tilted(sheet+content+tape(x+w*.6,y-17,Math.min(w*.34,116),5),angle,x+w/2,y+h/2);
 }
 function graphPaper(x,y,w,h){
  const grid=id+'-grid-'+(++serial);
  return scrap(x,y,w,h,paper,4)
   +`<defs><pattern id="${grid}" width="18" height="18" patternUnits="userSpaceOnUse"><path d="M0 18V0H18" stroke="#4f676e" fill="none" opacity=".32"/></pattern></defs>
    <rect x="${x+3}" y="${y+3}" width="${w-6}" height="${h-6}" fill="url(#${grid})"/>`;
 }
 function barcode(x,y,w){
  const units=32,step=w/units;
  return Array.from({length:units},(_,i)=>
   `<rect x="${x+i*step}" y="${y}" width="${step*(1+(i*7)%5)/6}" height="32" fill="${carbon}"/>`).join('');
 }
 function stats(rows,top){
  return rows.map(([value,label,color=paper],i)=>{
   const x=i?292:35,w=rows.length===1?465:212;
   return display(value,x,top+62,76,w,color)+mono(label,x,top+93,w);
  }).join('');
 }

 function eye(x,y,w,h,angle){
  const clip=id+'-eye';
  const print=`<defs><clipPath id="${clip}"><path d="${tornEdge(x+7,y+7,w-14,h-14,5,random)}"/></clipPath></defs>`
   +scrap(x,y,w,h,paper,7)
   +`<image href="${art}eye.webp" x="${x}" y="${y}" width="${w}" height="${h}" preserveAspectRatio="xMidYMid slice" clip-path="url(#${clip})"/>`;
  return tilted(reveal('print',print)+tape(x+w*.34,y-14,w*.3,-5)
   +mark('circle',x+w*.195,y+h*.215,w*.61,h*.61,red,-6,1),angle,x+w/2,y+h/2);
 }
 function page({who,source,title,body}){
  const number=n=>String(n).padStart(2,'0');
  return `<svg xmlns="http://www.w3.org/2000/svg" class="story-card" data-scrapbook="true" viewBox="0 0 540 960" width="540" height="960" role="img" aria-labelledby="${id}-title">
  <title id="${id}-title">${esc(title)}</title>
  <defs>
   <filter id="${id}-silver" color-interpolation-filters="sRGB"><feColorMatrix type="saturate" values="0"/><feComponentTransfer>
    <feFuncR type="linear" slope="1.16" intercept="-.018"/><feFuncG type="linear" slope="1.13" intercept="-.018"/><feFuncB type="linear" slope="1.09" intercept="-.015"/>
   </feComponentTransfer></filter>
   <filter id="${id}-noise"><feTurbulence type="fractalNoise" baseFrequency=".45" numOctaves="3" stitchTiles="stitch"/><feColorMatrix type="saturate" values="0"/></filter>
   <pattern id="${id}-fiber" width="96" height="96" patternUnits="userSpaceOnUse"><rect width="96" height="96" filter="url(#${id}-noise)"/></pattern>
   <pattern id="${id}-dots" width="2.4" height="2.4" patternUnits="userSpaceOnUse" patternTransform="rotate(18)"><circle cx="1" cy="1" r=".65" fill="#080809"/></pattern>
  </defs>
  <rect width="540" height="960" fill="#0b0b0d"/>
  <image aria-hidden="true" href="${art}paper.webp" width="540" height="960" preserveAspectRatio="none"/>
  ${display('TRENCHBOOK ’26',34,47,27,163)}
  ${mono(who,284,45,151,16,paper,'middle')}
  ${mono(number(index+1)+' / '+number(total),506,45,116,16,paper,'end')}
  ${line(34,61,472)}${body}${line(34,902,472)}
  ${mono(source.toUpperCase(),34,932,302,14)}
  ${mono('TRENCHBOOK.FUN',506,932,165,15,paper,'end')}
  </svg>`;
 }
 return {page,display,mono,italic,line,scrap,tape,sticker,picture,print,title,eye,variant,
  heading,ticket,graphPaper,barcode,stats};
}
