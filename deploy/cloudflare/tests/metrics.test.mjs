import {test} from 'node:test';
import assert from 'node:assert/strict';
import {browserMetric,savedJobMetric} from '../src/metrics.mjs';
import {isPrivateRoute} from '../src/clerk-auth.mjs';
import {recapTracker,referral} from '../../../web/metrics.js';

const origin='https://trenchbook.fun';
function metric(path,event,{headers,method='POST',body,signedIn=false}={}){
 return browserMetric(new Request(origin+path,{method,body,headers:{
  Origin:origin,'X-Trenchbook-Event':event,'X-Trenchbook-Source':'x','X-Trenchbook-Screen':'narrow',...headers
 }}),signedIn).status;
}

test('allowlisted traffic fields only and signed-in member interactions',t=>{
 const rows=[];
 t.mock.method(console,'info',data=>rows.push(data));
 assert.equal(isPrivateRoute('/api/me/event'),true);
 assert.equal(metric('/_visit','page_view'),204);
 for(const event of ['recap_view','share_click','video_download']){
  assert.equal(metric('/api/me/event',event),400);
  assert.equal(metric('/api/me/event',event,{signedIn:true}),204);
  assert.equal(metric('/_visit',event),400);
 }
 assert.equal(metric('/api/me/event','wrap_created',{signedIn:true}),400);
 assert.equal(metric('/_visit','page_view',{headers:{Origin:'https://other.invalid'}}),400);
 assert.equal(metric('/_visit','page_view',{headers:{'X-Trenchbook-Source':'private.example'}}),400);
 assert.equal(metric('/_visit','page_view',{headers:{'X-Trenchbook-Screen':'@handle'}}),400);
 assert.equal(metric('/_visit','page_view',{body:'wallet'}),400);
 assert.equal(metric('/_visit?token=abc','page_view'),400);
 assert.equal(metric('/_visit','page_view',{method:'GET'}),400);
 assert.deepEqual(rows.map(r=>r.tbEvent),['page_view','recap_view','share_click','video_download']);
 assert.deepEqual(rows[0],{message:'Trenchbook activity',tbEvent:'page_view',tbAnalytics:'v1',tbSource:'x',tbScreen:'narrow'});
 assert.deepEqual(Object.keys(rows[1]).sort(),['message','tbAnalytics','tbEvent']);
});

test('stored creation jobs emit once per transition without personal data',async t=>{
 const rows=[];
 t.mock.method(console,'info',data=>rows.push(data));
 const job={platform:'combined',owner:'private',inputs:{wallet:'private'},wrapId:'private'};
 for(const status of ['queued','running','running','complete','insufficient-data','failed','interrupted']){
  const req=new Request('https://gateway/files',{method:'PUT',body:JSON.stringify({...job,status})});
  const copy=req.clone();
  assert.deepEqual(await req.json(),{...job,status});
  await savedJobMetric(copy);
 }
 await savedJobMetric(Response.json({status:'queued',platform:'combined'}));
 await savedJobMetric(new Response('malformed'));
 assert.deepEqual(rows.map(r=>r.tbEvent),['wrap_started','wrap_created','wrap_insufficient_data','wrap_failed','wrap_interrupted']);
 assert.ok(!JSON.stringify(rows).includes('private'));
});

test('count a visible recap only once until the reader leaves it',()=>{
 const views=[];
 const show=recapTracker(event=>views.push(event));
 show(true,false);show(false,true);
 assert.equal(views.length,0);
 show(true,true);show(true,false);show(true,true);show(true,true);
 assert.equal(views.length,1);
 show(false,true);show(true,true);
 assert.deepEqual(views,['recap_view','recap_view']);
});

test('referrals only emit coarse labels',()=>{
 assert.equal(referral('https://t.co/slug?handle=foo'),'x');
 assert.equal(referral('https://mobile.twitter.com/u'),'x');
 assert.equal(referral('https://x.com.other.invalid/'),'other');
 assert.equal(referral('https://www.google.co.in/search?q=secret'),'search');
 assert.equal(referral('https://trenchbook.fun/watch/book-test'),'internal');
 assert.equal(referral(''),'direct_or_unknown');
});
