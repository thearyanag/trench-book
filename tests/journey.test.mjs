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
