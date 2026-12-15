// Compile SVG to a small, ordered tree. resvg rasterizes detailed illustrations,
// filtered portraits, gradients and paper once. Skia paints the live text,
// animated paths, clipping and transforms at each exact presentation time.
import {Resvg} from '@resvg/resvg-js';
import {createCanvas,ImageData,Path2D,DOMMatrix,loadImage} from '@napi-rs/canvas';
import {svgPathProperties} from 'svg-path-properties';
import {kids,track} from './scene.mjs';
import fs from 'node:fs';
import path from 'node:path';

const attr=(n,key,def='')=>n.getAttribute(key)??def;
const num=(n,key,def=0)=>Number(attr(n,key,def));
const ref=s=>s.match(/^url\(#(.+)\)$/)?.[1];
const rect=(x,y,w,h)=>[x,y,x+w,y+h];
const union=boxes=>boxes.reduce((a,b)=>[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[2],b[2]),Math.max(a[3],b[3])]);
function matrix(value){
 let m=new DOMMatrix();
 for(const [,op,args] of value.matchAll(/(\w+)\(([^)]+)\)/g)){
  const [x,y=0,z=0]=args.trim().split(/[ ,]+/).map(Number);
  if(op==='rotate')m=m.translate(y,z).rotate(x).translate(-y,-z);
  else if(op==='translate')m=m.translate(x,y);
  else if(op==='scale')m=m.scale(x,y||x);
  else throw Error('Unsupported SVG transform '+op);
 }
 return m;
}
function bounds(m,[l,t,r,b]){
 if(!m)return [l,t,r,b];
 return union([[l,t],[l,b],[r,t],[r,b]].map(([x,y])=>{
  const pt=m.transformPoint({x,y});return [pt.x,pt.y,pt.x,pt.y];
 }));
}
function shape(n){
 const p=new Path2D();
 if(n.tagName==='path')return new Path2D(attr(n,'d'));
 if(n.tagName==='rect')p.rect(num(n,'x'),num(n,'y'),num(n,'width'),num(n,'height'));
 else if(n.tagName==='circle')p.arc(num(n,'cx'),num(n,'cy'),num(n,'r'),0,2*Math.PI);
 else throw Error('Missing shape '+n.tagName);
 return p;
}
const rasters=new Map();
function raster(markup,defs,[l,t,r,b]){
 const left=Math.floor(l)-1,top=Math.floor(t)-1,w=Math.ceil(r)-left+1,h=Math.ceil(b)-top+1;
 const svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="'+w*2+'" height="'+h*2+'" viewBox="'+[left,top,w,h].join(' ')+'">'+defs+markup+'</svg>';
 const image=new Resvg(svg,{font:{loadSystemFonts:false}}).render();
 const data=image.pixels;
 // tiny-skia returns premultiplied RGBA, Canvas ImageData takes straight RGBA.
 for(let i=3;i<data.length;i+=4){
  const a=data[i];
  if(a>0&&a<255){
   data[i-3]=Math.min(255,Math.round(data[i-3]*255/a));
   data[i-2]=Math.min(255,Math.round(data[i-2]*255/a));
   data[i-1]=Math.min(255,Math.round(data[i-1]*255/a));
  }
 }
 const c=createCanvas(w*2,h*2);
 c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(data.buffer,data.byteOffset,data.byteLength),w*2,h*2),0,0);
 return ctx=>ctx.drawImage(c,left,top,w,h);
}
async function imageLayer(n,web,defs){
 const href=attr(n,'href'),x=num(n,'x'),y=num(n,'y'),w=num(n,'width'),h=num(n,'height');
 if(!/^\/assets\/[\w./-]+$/.test(href)||href.includes('..'))throw Error('Unsafe artwork reference');
 const file=path.resolve(web,'.'+href);
 if(!fs.realpathSync(file).startsWith(fs.realpathSync(web)+'/assets/'))throw Error('Artwork escaped bundle');
 const key=[href,w,h,attr(n,'filter')].join(':');
 let paint=rasters.get(key);
 if(!paint){
  const data=fs.readFileSync(file);
  const isWebp=data.subarray(8,12).toString()==='WEBP';
  if(isWebp&&!attr(n,'filter')&&attr(n,'preserveAspectRatio')==='none'){
   const img=await loadImage(data);
   const c=createCanvas(Math.ceil(w*2),Math.ceil(h*2));
   const g=c.getContext('2d');g.imageSmoothingQuality='high';g.drawImage(img,0,0,c.width,c.height);
   paint=ctx=>ctx.drawImage(c,0,0,w,h);
  }else{
   let bytes=data;
   if(isWebp){
    const img=await loadImage(data),canvas=createCanvas(img.width,img.height);
    canvas.getContext('2d').drawImage(img,0,0);bytes=canvas.encodeSync('png');
   }
   const filt=attr(n,'filter'),mime=bytes[0]===255?'jpeg':bytes[0]===71?'gif':'png';
   const markup='<image width="'+w+'" height="'+h+'" preserveAspectRatio="'+attr(n,'preserveAspectRatio','xMidYMid meet')+'" '+(filt?'filter="'+filt+'" ':'')+'xlink:href="data:image/'+mime+';base64,'+bytes.toString('base64')+'"/>';
   paint=raster(markup,filt?defs:'',[0,0,w,h]);
  }
  rasters.set(key,paint);
 }
 return {box:rect(x,y,w,h),paint:ctx=>{ctx.translate(x,y);paint(ctx)}};
}

let measure;
function textLayer(n){
 measure??=createCanvas(2,2).getContext('2d');
 const label=n.textContent, x=num(n,'x'),y=num(n,'y'),size=num(n,'font-size');
 const font=attr(n,'font-style','normal')+' '+attr(n,'font-weight','500')+' '+size+'px "'+attr(n,'font-family')+'"';
 const spacing=num(n,'letter-spacing')+'px';
 measure.font=font;measure.letterSpacing=spacing;
 const m=measure.measureText(label);
 const width=num(n,'textLength')||m.width;
 const left=x-({middle:.5,end:1,start:0}[attr(n,'text-anchor','start')])*width;
 const fill=attr(n,'fill'),scale=width/(m.width||1);
 return {box:[left,y-m.fontBoundingBoxAscent,left+width,y+m.fontBoundingBoxDescent],paint(ctx){
  ctx.translate(left,y);ctx.scale(scale,1);
  ctx.font=font;ctx.letterSpacing=spacing;ctx.fillStyle=fill;ctx.fillText(label,0,0);
 }};
}
function shapeLayer(n,defs){
 const p=shape(n),box=p.computeTightBounds();
 const fill=attr(n,'fill','black'),stroke=attr(n,'stroke'),lw=num(n,'stroke-width',1);
 if(ref(fill)){
  // Render the textured cutout as one static layer. Opacity is applied by Skia.
  const el=n.cloneNode(true);el.removeAttribute('opacity');
  return {box,paint:raster(el.toString(),defs,box)};
 }
 const fixed=attr(n,'vector-effect')==='non-scaling-stroke';
 const length=track(n)?.dash?new svgPathProperties(attr(n,'d')).getTotalLength():0;
 const fillAlpha=num(n,'fill-opacity',1),strokeAlpha=num(n,'stroke-opacity',1);
 return {box,paint(ctx,t){
  if(fill!=='none'){
   const opacity=ctx.globalAlpha;ctx.globalAlpha=opacity*fillAlpha;
   ctx.fillStyle=fill;ctx.fill(p);ctx.globalAlpha=opacity;
  }
  if(!stroke||stroke==='none'||t===0)return;
  ctx.globalAlpha*=strokeAlpha;
  ctx.strokeStyle=stroke;ctx.lineWidth=lw;
  ctx.lineCap=attr(n,'stroke-linecap','butt');ctx.lineJoin=attr(n,'stroke-linejoin','miter');
  if(fixed){
   const transformed=new Path2D(p).transform(ctx.getTransform());
   ctx.resetTransform();
   if(length&&t<1){const l=new svgPathProperties(transformed.toSVGString()).getTotalLength();ctx.setLineDash([l*t,l*2])}
   ctx.stroke(transformed);
  }else{
   if(length&&t<1)ctx.setLineDash([length*t,length*2]);
   ctx.stroke(p);
  }
 }};
}

export async function compileScene(scene,web){
 const svg=scene.svg;
 const defs=Array.from(svg.getElementsByTagName('defs')).map(n=>n.toString()).join('');
 const clips=new Map(Array.from(svg.getElementsByTagName('clipPath')).map(n=>[n.getAttribute('id'),shape(kids(n)[0])]));
 async function compile(n){
  if(['defs','title'].includes(n.tagName))return null;
  let layer;
  if(n.tagName==='g'){
   const children=(await Promise.all(kids(n).map(compile))).filter(Boolean);
   if(!children.length)return null;
   layer={box:union(children.map(c=>c.box)),paint:(g,t,ms)=>{for(const c of children)c.draw(g,ms)}};
  }else if(n.tagName==='text')layer=textLayer(n);
  else if(n.tagName==='image')layer=await imageLayer(n,web,defs);
  else layer=shapeLayer(n,defs);
  const anim=track(n),m=attr(n,'transform')?matrix(attr(n,'transform')):null;
  const clip=clips.get(ref(attr(n,'clip-path')));
  const [l,t,r,b]=layer.box;
  const origin=n.style.transformOrigin;
  const ox=origin==='left center'?l:(l+r)/2,oy=origin==='center bottom'?b:(t+b)/2;
  const opacity=num(n,'opacity',1);
  // Opacity belongs to the group as a whole. Fading each child separately
  // would expose fallback initials and tape backing under opaque photographs.
  let fadeLayer;
  const fadeGroup=anim&&n.tagName==='g'&&!anim.clip;
  return {box:bounds(m,layer.box),draw(g,ms){
   const f=anim?.sample(ms);
   if(f&&(f.alpha===0||(!f.fraction&&(anim.dash||anim.clip))))return;
   g.save();
   if(m)g.transform(m.a,m.b,m.c,m.d,m.e,m.f);
   g.globalAlpha*=f&&!anim.clip&&!anim.dash?f.alpha:opacity;
   if(f){
    if(f.x||f.y)g.translate(f.x,f.y);
    if(f.rot||f.sx!==1||f.sy!==1){g.translate(ox,oy);if(f.rot)g.rotate(f.rot);g.scale(f.sx,f.sy);g.translate(-ox,-oy)}
    if(anim.clip&&f.fraction<1){
     g.beginPath();g.rect(l,t,(r-l)*(anim.clip==='x'?f.fraction:1),(b-t)*(anim.clip==='y'?f.fraction:1));g.clip();
    }
   }
   if(clip)g.clip(clip);
   if(fadeGroup&&f.alpha<1){
    if(!fadeLayer){
     const x=Math.floor(l)-3,y=Math.floor(t)-3;
     const c=createCanvas(2*(Math.ceil(r)-x+3),2*(Math.ceil(b)-y+3));
     const local=c.getContext('2d');
     local.scale(2,2);local.translate(-x,-y);
     layer.paint(local,1,ms);
     fadeLayer={c,x,y};
    }
    const {c,x,y}=fadeLayer;
    g.drawImage(c,x,y,c.width/2,c.height/2);
   }else layer.paint(g,f?.fraction??1,ms);
   g.restore();
  }};
 }
 const children=(await Promise.all(kids(svg).map(compile))).filter(Boolean);
 return {render(canvas,ms,last){
  const g=canvas.getContext('2d');
  g.resetTransform();g.fillStyle='#09090b';g.fillRect(0,0,canvas.width,canvas.height);
  const incoming=scene.incoming?.sample(ms);
  g.save();g.scale(2,2);
  if(incoming?.x)g.translate(incoming.x,0);
  for(const item of children)item.draw(g,ms);
  g.restore();
  if(incoming?.x&&last)g.drawImage(last,2*incoming.x-canvas.width,0);
 }};
}
