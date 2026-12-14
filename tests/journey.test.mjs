import {test} from 'node:test';
import assert from 'node:assert/strict';
import {renderCard} from '../web/cards.js';
import {recapSelection} from '../web/recap.js';
import {entryRoute} from '../web/entry-route.js';

test('sign-in and brand-home entry always lead to source entry',()=>{
 for(const path of ['/','/sign-in','/sign-up','/sso-callback','/sign-in/'])assert.equal(entryRoute(path),'/create');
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
