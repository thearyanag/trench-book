// Backend-only rendering in a fresh headless profile. It never uses user tabs,
// browser cookies, external assets, provider APIs, or model credentials.
import puppeteer from 'puppeteer-core';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';

const [url,output]=process.argv.slice(2);
if(!url?.startsWith('http://127.0.0.1:')||!output)throw Error('Invalid render request');
const report=value=>process.stdout.write(JSON.stringify(value)+'\n');
function chrome(){
 for(const file of [process.env.BAGLORE_CHROME_PATH,process.env.PUPPETEER_EXECUTABLE_PATH])if(file&&fs.existsSync(file))return file;
 const cache=path.join(os.homedir(),'.cache/hyperframes/chrome/chrome-headless-shell');
 if(fs.existsSync(cache))for(const version of fs.readdirSync(cache).sort().reverse()){
  const folder=path.join(cache,version);for(const child of fs.readdirSync(folder)){
   const file=path.join(folder,child,process.platform==='win32'?'chrome-headless-shell.exe':'chrome-headless-shell');if(fs.existsSync(file))return file;
  }
 }
 for(const file of ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/chromium','/usr/bin/chromium-browser','/usr/bin/google-chrome'])if(fs.existsSync(file))return file;
 throw Error('Configure BAGLORE_CHROME_PATH with a local Chromium executable');
}
let browser,encoder;
const deadline=setTimeout(()=>{encoder?.kill('SIGTERM');browser?.close().finally(()=>process.exit(2));},600000);
try{
 const args=['--hide-scrollbars','--disable-background-networking','--disable-sync','--no-first-run','--disable-dev-shm-usage'];
 if(process.env.BAGLORE_CHROME_NO_SANDBOX==='1')args.push('--no-sandbox');
 browser=await puppeteer.launch({executablePath:chrome(),headless:true,args});
 const page=await browser.newPage();await page.setViewport({width:1080,height:1920,deviceScaleFactor:1});
 await page.setRequestInterception(true);const origin=new URL(url).origin;
 page.on('request',request=>{const target=request.url();if(target.startsWith(origin+'/')||target.startsWith('data:')||target.startsWith('blob:'))request.continue();else request.abort();});
 const errors=[];page.on('pageerror',()=>errors.push('Renderer script error'));
 await page.goto(url,{waitUntil:'networkidle0',timeout:45000});
 await page.waitForFunction('window.bagloreVideo || window.bagloreVideoError',{timeout:30000});
 if(await page.evaluate(()=>!!window.bagloreVideoError))throw Error('Render snapshot unavailable');
 const metadata=await page.evaluate(()=>({plan:window.bagloreVideo.plan,texts:window.bagloreVideo.texts}));
 if(!metadata.plan.frames||metadata.plan.duration>300)throw Error('Invalid film duration');
 fs.writeFileSync(path.join(path.dirname(output),'plan.json'),JSON.stringify(metadata,null,2));
 report({phase:'rendering',progress:5,frames:metadata.plan.frames,duration:metadata.plan.duration});
 encoder=spawn('ffmpeg',['-v','error','-y','-f','image2pipe','-vcodec','mjpeg','-framerate','30','-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',output],{stdio:['pipe','ignore','pipe']});
 let encoderError='';encoder.stderr.on('data',d=>{encoderError=(encoderError+d).slice(-3000)});
 encoder.stdin.on('error',()=>{});
 const encoded=new Promise((resolve,reject)=>{encoder.on('error',reject);encoder.on('close',code=>code===0?resolve():reject(Error('Video encoding failed')))});
 // Attach immediately, including during capture, to avoid unhandled rejections.
 encoded.catch(()=>{});
 let cached,index=-1,still=false,screenshots=0;
 for(let number=0;number<metadata.plan.frames;number++){
  const chapter=metadata.plan.chapters.findLast(c=>number>=c.startFrame);
  if(index!==chapter.index||!still){
   const state=await page.evaluate(n=>window.bagloreVideo.render(n),number);index=state.index;still=state.still;
   cached=await page.screenshot({type:'jpeg',quality:94});screenshots++;
  }
  if(number===0)fs.writeFileSync(path.join(path.dirname(output),'opening.jpg'),cached);
  if(number===chapter.startFrame+Math.floor(chapter.frames/2))fs.writeFileSync(path.join(path.dirname(output),`chapter-${String(index+1).padStart(2,'0')}.jpg`),cached);
  if(!encoder.stdin.write(cached))await Promise.race([once(encoder.stdin,'drain'),encoded.then(()=>{throw Error('Encoder ended early')})]);
  if(number%30===0)report({phase:'rendering',progress:5+Math.floor(number/metadata.plan.frames*80),frame:number});
 }
 encoder.stdin.end();await encoded;
 if(errors.length)throw Error('Renderer script failed');
 report({phase:'picture-ready',progress:86,screenshots,frames:metadata.plan.frames});
}catch(error){
 encoder?.kill('SIGTERM');process.stderr.write(String(error?.stack||error).slice(0,4000)+'\n');process.exitCode=1;
}finally{clearTimeout(deadline);await browser?.close();}
