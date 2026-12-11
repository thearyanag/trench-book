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
