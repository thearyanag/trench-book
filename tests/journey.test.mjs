import {test} from 'node:test';
import assert from 'node:assert/strict';
import {renderCard} from '../web/cards.js';
import {recapSelection} from '../web/recap.js';
import {entryRoute,publicPage} from '../web/entry-route.js';
import {parseSources} from '../web/sources.js';
import {createRecapExport,matchesRecap,videoControl} from '../web/video-export.js';
import {yearbookPhoto} from '../web/yearbook-photo.js';
import {editionTitle,titleMottos} from '../web/edition-title.js';

const clerkPhoto=src=>'https://img.clerk.com/'+Buffer.from(JSON.stringify({type:'proxy',src})).toString('base64url');
test('yearbook portraits request the larger X image and retain the Clerk fallback',()=>{
 for(const ext of ['jpg','png','webp']){
  const base='https://pbs.twimg.com/profile_images/1234/a_B-23';
  const url=clerkPhoto(base+'_normal.'+ext);
  assert.deepEqual(yearbookPhoto(url),{src:base+'_400x400.'+ext,fallback:url});
 }
});

test('only known X thumbnail paths can replace the supplied Clerk portrait',()=>{
 const normal='https://pbs.twimg.com/profile_images/1234/abc_normal.jpg';
 for(const url of ['https://img.clerk.com/opaque',clerkPhoto(normal.replace('.com/','.com.example/')),
  clerkPhoto(normal.replace('profile_images','media')),clerkPhoto(normal+'?variant=other'),
  clerkPhoto(normal.replace('_normal','_400x400')),clerkPhoto(normal.replace('1234','..'))]){
  assert.deepEqual(yearbookPhoto(url),{src:url});
 }
 for(const url of [null,'',normal,'https://img.clerk.com.example/avatar'])assert.equal(yearbookPhoto(url),null);
});

test('the cover and class are public while a sign-in goes to the source form',()=>{
 for(const path of ['/','/class','/class/reader_1'])assert.ok(publicPage(path));
 for(const path of ['/create','/my','/watch/book','/class/a/b'])assert.ok(!publicPage(path));
 assert.equal(entryRoute('/'),'/');
 for(const path of ['/sign-in','/sign-up','/sso-callback','/sign-in/'])assert.equal(entryRoute(path),'/create');
});

test('multi-paste normalizes share links and keeps the full Solana address',()=>{
 const wallet='11111111111111111111111111111111';
 const input='https://fomo.family/profile/reader?source=share_link&r=abc\nwww.pump.fun/profile/other/, '+wallet+' fomo.family/profile/reader';
 assert.deepEqual(parseSources(input),{wallet,fomo:'https://fomo.family/profile/reader',pump:'https://pump.fun/profile/other'});
});

test('invalid or conflicting pastes cannot replace a previously selected source',()=>{
 const current={fomo:'https://fomo.family/profile/reader'};
 for(const input of ['pump.fun/profile/ok fomo.family/profile/different','https://pump.fun.fake/profile/me',
  '2'.repeat(32),'https://pump.fun/profile/../wrong','https://somebody@fomo.family/profile/foo']){
  assert.throws(()=>parseSources(input,current));
  assert.deepEqual(current,{fomo:'https://fomo.family/profile/reader'});
 }
});

test('owned results, progress, and explicitly requested saved editions retain their routes',()=>{
 for(const path of ['/create','/my','/creating/a-job','/ready/book-owned','/watch/book-owned','/share/book-owned'])assert.equal(entryRoute(path),path);
});

const cover={id:'cover',kind:'cover',title:'Cover',values:{}};
const call={id:'call',kind:'best-call',token:{label:'$ONE'},values:{peak:11.85}};
const thesis={id:'thesis',kind:'fomo-thesis',token:{label:'$TWO'},values:{reportedPnl:'425.39'}};
const summary={id:'summary',kind:'summary',title:'Recap',personalRecap:true,values:{recapAligned:true,stories:[
 {cardId:'call',label:'Best public call',token:call.token,value:11.85,type:'multiple',source:'Pump · historical peak'},
 {cardId:'thesis',label:'Fomo thesis',token:thesis.token,value:'425.39',type:'money',source:'Fomo · reported result'}]}};
const model={sourceType:'personal',profile:{handle:'@reader'},period:{label:'2026',timezone:'UTC'},stats:{swaps:93,activeDays:37},cards:[cover,call,thesis,summary]};
const render=(recap,options={})=>renderCard(cover,model,{handle:true,amounts:true,...options},{index:3,total:4,bookRecap:recap});

test('bound recap keeps historical price multiples separate from reported results and honors privacy',()=>{
 const svg=render(summary);assert.ok(svg.includes('11.85×'));assert.ok(svg.includes('+$425.39'));
 assert.ok(svg.includes('Pump · historical peak'));assert.ok(svg.includes('Fomo · reported result'));
 const hidden=render(summary,{handle:false,amounts:false});assert.ok(!hidden.includes('@reader'));assert.ok(!hidden.includes('425.39'));assert.ok(hidden.includes('•••'));
});

test('removing a thesis removes its result from the bound recap',()=>{
 const recap=recapSelection([cover,call,summary]).find(card=>card.id==='summary');
 const svg=render(recap);assert.ok(!svg.includes('425.39'));assert.ok(!svg.includes('$TWO'));assert.ok(svg.includes('11.85×'));
});

test('factual fallback recaps retain signed Fomo highlights and drop removed positions',()=>{
 const gain={id:'gain',kind:'fomo-position',factualCopy:true,values:{id:'p1',reportedPnl:'695.32',token:{label:'$GAIN'}}};
 const loss={id:'loss',kind:'fomo-top-five',factualCopy:true,positions:[{id:'p2',reportedPnl:'-741.02',token:{label:'$LOSS'}}]};
 const activity={id:'activity',kind:'soulmate',factualCopy:true,token:{label:'$COIN'},values:{swap_transactions:5},walletLabel:'Wallet'};
 const end={id:'summary',kind:'summary',personalRecap:true,values:{recapAligned:true}};
 const all=recapSelection([cover,gain,loss,activity,end]).at(-1);
 assert.deepEqual(all.values.stories.map(s=>s.cardId),['gain','loss']);
 assert.deepEqual(all.values.stories.map(s=>s.value),['695.32','-741.02']);
 assert.ok(all.values.stories.every(s=>s.source==='Fomo · reported result'));
 const removed=recapSelection([cover,loss,activity,end]).at(-1);
 assert.deepEqual(removed.values.stories.map(s=>s.cardId),['loss','activity']);
 assert.ok(!removed.values.stories.some(s=>s.token?.label==='$GAIN'));
});

test('the final card uses only selected chapters, even with old dollar preferences',()=>{
 const hold={id:'hold',kind:'conviction',token:{label:'$HELD'},values:{holding_seconds_in_period:95*86400}};
 const people={id:'friends',kind:'fomo-people',values:{profiles:[{handle:'friend'}]}};
 const win={...thesis,values:{...thesis.values,returnRatio:'2.147'}};
 const loss={id:'loss',kind:'fomo-top-five',positions:[{token:{label:'$RED'},reportedPnl:'-94.49',returnRatio:'-0.951'}]};
 const cards=[cover,hold,people,{...call,values:{...call.values,quote:'paid $300 here'}},win,loss,summary];
 const full={...model,cards,profile:{...model.profile,avatarUrl:'/assets/profiles/reader.jpg'}};
 const render=(chapters,handle)=>renderCard(summary,full,{handle,amounts:true},{chapters});
 const result=render(cards,true);
 for(const text of ['@reader','BELIEVER.','95 days in $HELD','@friend','11.85×','CALL TO PEAK','+214.7%','−95.1%','TRENCHBOOK.FUN'])assert.ok(result.includes(text),text);
 assert.doesNotMatch(result,/\$300|425\.39|94\.49|•••/);
 const edited=render([cover,win,summary],false);
 assert.match(edited,/\+214\.7%/);
 assert.doesNotMatch(edited,/BELIEVER|@reader|reader\.jpg|@friend|\$RED|\$ONE|11\.85×/);
});

test('missing return bases never become zero returns or dollar amounts in a shared recap',()=>{
 const trade={id:'trade',kind:'breakthrough',values:{realized_pnl_usd_gross:24},token:{label:'$TRADE'}};
 const render=entrySpend=>renderCard(summary,model,{handle:true,amounts:false},{chapters:[cover,thesis,{...trade,entrySpend},summary]});
 for(const value of [null,0,'',-10])assert.doesNotMatch(render(value),/%|\$24|425\.39|NaN|undefined|Infinity/);
 assert.match(render('96'),/\+25\.0%/);
});

test('Fomo-only videos show returns and use a dash if the cost basis is absent',()=>{
 const rows=[{token:{label:'$ONE'},reportedPnl:'-60',returnRatio:'-0.3'},{token:{label:'$TWO'},reportedPnl:'-20',returnRatio:null}];
 const card={kind:'fomo-top-five',title:'Losses',values:{},outcome:'loss',positions:rows};
 const svg=renderCard(card,{...model,sourceType:'fomo'},{amounts:false,handle:true});
 assert.match(svg,/−30\.0%/);assert.match(svg,/>—</);
 assert.doesNotMatch(svg,/•••|0\.0%<\/text>.*0\.0%<\/text>|\$60|\$20/);
});

test('a four-photo spread lists only visible mutuals, with deterministic placement and safe initials',()=>{
 const profiles=['alfa','bravo','charlie','delta','echo'].map(handle=>({handle}));
 profiles[0].avatarUrl='/assets/profiles/alfa.jpg';
 const card={kind:'fomo-people',values:{profiles,observedCount:200},title:'Mutuals'};
 const draw=()=>renderCard(card,model,{amounts:false,handle:true});
 const first=draw();
 for(const profile of profiles.slice(0,4))assert.ok(first.includes('@'+profile.handle));
 assert.match(first,/4 MUTUALS/);
 assert.doesNotMatch(first,/@echo|200 MUTUALS|undefined/);
 assert.match(first,/alfa\.jpg/);
 assert.match(first,/>BR<\/text>/);
 const transforms=svg=>Array.from(svg.matchAll(/transform="rotate\([^)]+\)"/g),m=>m[0]);
 renderCard(cover,model,{handle:true,amounts:true});
 assert.deepEqual(transforms(first),transforms(draw()));
 const single=renderCard({...card,kind:'reciprocal',values:{profiles:[{handle:'a&<b'}]}},model,{handle:true});
 assert.match(single,/>1 MUTUAL</);
 assert.match(single,/@a&amp;&lt;b/);
});

test('the holding chapter reflects the actual token, time and position status',()=>{
 const hold={kind:'conviction',title:'Hold',token:{label:'$HOLD',logoUrl:'/assets/tokens/hold.png'},
  values:{holding_seconds_in_period:47*3600,episode_opened_at:'2026-01-01T00:00:00Z',still_open:false}};
 const closed=renderCard(hold,model,{handle:false});
 assert.match(closed,/1d 23h/);
 assert.match(closed,/\$HOLD/);
 assert.match(closed,/hold\.png/);
 assert.match(closed,/CLOSED/);
 assert.doesNotMatch(closed,/@reader|still|holding\./);
 const open=renderCard({...hold,values:{...hold.values,still_open:true},factualCopy:true,editorialHeadline:['YOUR','LONGEST','HOLD.']},
  {...model,period:{...model.period,to:'2026-01-03T00:00:00Z'}},{handle:true});
 assert.match(open,/JAN 3/);
 assert.match(open,/holding\./);
 assert.doesNotMatch(open,/BLINK|CLOSED/);
});

test('a short fallback receipt has no invented rows and keeps private amounts out of exports',()=>{
 const card={kind:'fomo-top-five',outcome:'loss',title:'Losses',factualCopy:true,editorialHeadline:['THE TOUGHER','CHAPTERS.'],
  values:{},positions:[{token:{label:'$LOSS'},reportedPnl:'-1234.56',returnRatio:-.42}]};
 const render=amounts=>renderCard(card,model,{handle:true,amounts});
 assert.match(render(true),/−\$1,234\.56/);
 const exported=render(false);
 assert.match(exported,/−42\.0%/);
 assert.match(exported,/>1 POSITION</);
 assert.match(exported,/THE TOUGHER/);
 assert.doesNotMatch(exported,/1,234|TUITION|PAID IN FULL|ouch\.|>02</);
});

test('a call, a wallet gain and a later price move stay distinct in a shared scrapbook',()=>{
 const title='Trade';
 const token={label:'$PEN',logoUrl:'/assets/tokens/pen.webp'};
 const cards=[
  {title,token,kind:'best-call',values:{peak:4,price:.123,quote:'already in for $200',at:1780000000}},
  {title,token,kind:'breakthrough',entrySpend:'200',values:{realized_pnl_usd_gross:80}},
  {title,token,kind:'ran-after',values:{hypothetical_price_change:1.6},chart:{points:[{time:1,value:5},{time:2,value:13}]}}
 ];
 const svg=cards.map((c,index)=>renderCard(c,model,{amounts:false,handle:false},{index,total:cards.length}));
 for(const output of svg){
  assert.match(output,/scrapbook\/paper\.webp/);
  assert.match(output,/pen\.webp/);
  assert.doesNotMatch(output,/@reader|\$200|\$0\.123|\$80|NaN|undefined/);
 }
 assert.match(svg[0],/4\.00×.*FROM CALL TO PEAK/s);
 assert.match(svg[1],/\+40\.0%.*BEFORE FEES/s);
 assert.match(svg[2],/\+160\.0%.*PRICE RISE AFTER YOU SOLD/s);
 assert.match(svg[2],/data-motion="trace"/);
});

test('special editions without a realized return display activity without inventing P&L',()=>{
 const edition={kind:'special-edition',title:'A token',token:{label:'$PEN',network:'Solana'},
  specialEdition:{editionTag:'CLASSIC',art:'/assets/art/tokens/pen.png',caption:'A classic.',headline:['YOU TRADED','$PEN.']},
  values:{tradeCount:3,firstAt:'2026-02-15T00:00:00Z'}};
 const svg=renderCard(edition,model,{amounts:false,handle:true});
 assert.match(svg,/3 TRADES/);
 assert.match(svg,/pen\.png/);
 assert.doesNotMatch(svg,/FOMO RETURN|%|undefined|NaN/);
});

const moment=(kind,values)=>({id:kind,kind,token:{label:'$TEST'},values});
const holdFor=days=>moment('conviction',{holding_seconds_in_period:days*86400});
const byHour=(bins,total=10)=>moment('hours',{transaction_count:total,hourly_swap_transactions:bins,timezone:'Asia/Kolkata'});

test('every personality reaches the directory scorer and the shared recap',()=>{
 const samples=[
  ['The Lifer',{...holdFor(324),factualCopy:true}],
  ['The Believer',holdFor(30)],
  ['The Caller',call],
  ['The Voice',moment('fomo-thesis',{quote:'A public thought',likes:1})],
  ['The Regular',moment('fomo-repeat',{count:2})],
  ['The Loyalist',moment('soulmate',{active_days:5,swap_transactions:8})],
  ['The Connector',moment('fomo-people',{observedCount:5,profiles:[]})],
  ['The Night Owl',byHour({22:2,0:2,5:2,6:4})],
  ['The Explorer',null,{fomoTokens:10}],
  ['The Comeback Kid',null,{recoveredDrawdown:true}],
  ['On Record',null]
 ];
 assert.deepEqual(samples.map(([name])=>name).sort(),Object.keys(titleMottos).sort());
 for(const [name,card,data] of samples){
  const chapters=[cover,card,summary].filter(Boolean);
  const stats={...model.stats,...data};
  assert.equal(editionTitle(chapters,stats),name);
  const svg=renderCard(summary,{...model,stats},{handle:false},{chapters});
  assert.ok(svg.includes(name.toUpperCase()+'.'),name);
  assert.doesNotMatch(svg,/undefined|NaN|Infinity|A public thought/);
 }
});

test('scoring survives fallback copy, short holds and reordering without combining sources',()=>{
 const voice=moment('fomo-thesis',{quote:'Public thesis',likes:2});
 const cards=[cover,{...holdFor(12),factualCopy:true},voice,summary];
 assert.equal(editionTitle(cards,{tokens:88}),'The Voice');
 assert.equal(editionTitle([...cards].reverse(),{tokens:88}),'The Voice');
 assert.equal(editionTitle([cover,summary],{tokens:6,fomoTokens:7}),'On Record');
 assert.equal(editionTitle([holdFor(180-1/86400)]),'The Believer');
 assert.equal(editionTitle([holdFor(180),voice,call]),'The Lifer');
 assert.equal(editionTitle([moment('returning',{full_exit_cycles:2})]),'The Regular');
 assert.equal(editionTitle([moment('reciprocal',{observedCount:5})]),'The Connector');
});

test('thin or malformed evidence cannot manufacture a public title',()=>{
 const sparse=[holdFor(29),holdFor(Infinity),moment('fomo-thesis',{quote:'Someone',likes:0,views:1000}),
  moment('fomo-thesis',{likes:5}),moment('best-call',{peak:1}),moment('fomo-repeat',{count:1}),
  moment('soulmate',{active_days:4}),moment('fomo-people',{observedCount:4}),
  byHour({0:9},9),byHour({0:5,6:5}),byHour({0:20}),byHour({24:10}),
  moment('drawdown',{post_exit_decline:0.99}),moment('breakthrough',{realized_pnl_usd_gross:60})];
 assert.equal(editionTitle([cover,...sparse,summary],{recoveredDrawdown:'false',tokens:9}),'On Record');
});


const snapshot={wrap:'book-one',snapshotId:'snap',cards:['cover','held','summary'],music:true,motion:true,timezone:'UTC',amounts:false,handle:true};
const video={wrapId:snapshot.wrap,id:'film-one',options:snapshot,currentRenderer:true,status:'complete'};

test('video download applies only to the matching edition and playback preferences',()=>{
 assert.ok(matchesRecap(video,snapshot));
 for(const change of [{wrap:'another'},{snapshotId:'new'},{music:false},{motion:false},{timezone:'Asia/Kolkata'},
  {cards:['cover','summary']},{cards:['cover','other','summary']},{handle:false}]){
  assert.equal(matchesRecap(video,{...snapshot,...change}),false);
 }
 assert.equal(matchesRecap({...video,options:{...snapshot,amounts:true}},snapshot),false);
 assert.equal(matchesRecap({...video,options:null},snapshot),false);
});

test('recap button reflects queued, active, complete and recoverable states',()=>{
 assert.equal(videoControl().label,'SAVE FULL VIDEO');
 assert.equal(videoControl({status:'queued'}).busy,true);
 assert.equal(videoControl({status:'rendering',progress:6}).label,'EXPORTING 6%');
 assert.equal(videoControl({status:'rendering',progress:100}).progress,99);
 assert.equal(videoControl(video).label,'DOWNLOAD VIDEO');
 for(const status of ['failed','interrupted'])assert.equal(videoControl({status}).label,'RETRY EXPORT');
});

test('one export per tap, no stale completion after changing edition, explicit archive still opens',async()=>{
 const button={style:{setProperty(){}},dataset:{},lastChild:{},querySelector:()=>({getAttribute(){}})};
 let resolveJob,submits=0;
 const api=async(path,body)=>{
  assert.equal(path,'/api/me/exports');assert.deepEqual(body,snapshot);submits++;
  return new Promise(resolve=>{resolveJob=resolve});
 };
 const controller=createRecapExport({button,api,prepare:async()=>{},toast:assert.fail});
 const old={...video,currentRenderer:false};
 controller.resume(snapshot,[old]);
 assert.equal(button.dataset.state,'idle');
 const pending=controller.activate(snapshot);
 await controller.activate(snapshot);
 assert.equal(button.disabled,true);assert.equal(submits,1);
 controller.reset();
 resolveJob(video);await pending;
 assert.equal(controller.ready,null);assert.equal(button.disabled,false);
 controller.resume(snapshot,[old],old);
 assert.equal(controller.ready,old);
 controller.resume(snapshot,[video]);
 assert.equal(controller.ready,video);
 controller.resume({...snapshot,motion:false},[video]);
 assert.equal(button.lastChild.textContent,'SAVE FULL VIDEO');
});

function videoButton(){
 return {style:{setProperty(){}},dataset:{},lastChild:{},querySelector:()=>({getAttribute(){}})};
}

test('only the third chapter starts background rendering, sharing the pending request with Save',async()=>{
 const button=videoButton(),requests=[];
 let finish;
 const controller=createRecapExport({button,prepare:async()=>{},toast:assert.fail,api:(path,body)=>{
  requests.push([path,body]);return new Promise(resolve=>{finish=resolve});
 }});
 controller.resume(snapshot,[]);
 await controller.whileWatching({...snapshot,wrap:'aryan'},2);
 await controller.whileWatching(snapshot,0);
 await controller.whileWatching(snapshot,1);
 assert.equal(requests.length,0);
 const pending=controller.whileWatching(snapshot,2);
 await controller.whileWatching(snapshot,3);
 await controller.activate(snapshot);
 assert.deepEqual(requests,[['/api/me/exports',{...snapshot,background:true}]]);
 finish(video);await pending;
 assert.equal(button.lastChild.textContent,'DOWNLOAD VIDEO');
 controller.resume(snapshot,[video]);
 await controller.whileWatching(snapshot,2);
 assert.equal(requests.length,1);
 assert.equal(controller.ready,video);
});

test('a deferred automatic export stays quiet and leaves manual Save available',async()=>{
 const button=videoButton(),requests=[];
 const controller=createRecapExport({button,prepare:async()=>{},toast:assert.fail,api:async(path,body)=>{
  requests.push(body);if(body.background)throw Error('Busy');return video;
 }});
 controller.resume(snapshot,[]);
 await controller.whileWatching(snapshot,2);
 await controller.whileWatching(snapshot,3);
 assert.equal(button.disabled,false);assert.equal(button.lastChild.textContent,'SAVE FULL VIDEO');
 await controller.activate(snapshot);
 assert.deepEqual(requests,[{...snapshot,background:true},snapshot]);
 assert.equal(controller.ready,video);
});

test('a late automatic completion cannot offer the old audio or card selection',async()=>{
 let finish;
 const controller=createRecapExport({button:videoButton(),prepare:async()=>{},toast:assert.fail,
  api:()=>new Promise(resolve=>{finish=resolve})});
 controller.resume(snapshot,[]);
 const pending=controller.whileWatching(snapshot,2);
 await Promise.resolve();
 controller.resume({...snapshot,music:false},[]);
 finish(video);await pending;
 assert.equal(controller.ready,null);
});
