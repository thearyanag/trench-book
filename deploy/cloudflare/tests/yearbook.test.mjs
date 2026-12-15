import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readYearbook} from '../src/yearbook.mjs';
import {STATE_PREFIX} from '../src/policy.mjs';

const identity=(id,username)=>({id,username:'ignored',email:'private',externalAccounts:[{
 provider:'oauth_x',username,verification:{status:'verified'},imageUrl:'https://img.clerk.com/example'
}]});
function savedLibrary(){
 const files=new Map(),base=STATE_PREFIX+'.cache/library/';
 const add=(id,{hide=false,created='2026-12-12',kind='best-call',state='curated',stats={},values={peak:4,count:3}}={})=>{
  const prefix=base+id+'/',book='book-'+(files.size+1).toString(16).padStart(32,'0');
  const record={id:book,snapshotId:'snapshot',createdAt:created,profile:{handle:'@wrong_identity'}};
  const index=files.get(prefix+'index.json')||{wraps:[]};
  index.wraps.unshift(record);files.set(prefix+'index.json',index);
  files.set(prefix+'wraps/'+book+'.json',{...record,editorial:{status:state},defaultSelection:['cover','story','summary'],
   stats,cards:[{id:'cover',kind:'cover'},{id:'story',kind,token:{label:'$SECRET'},factualCopy:state==='supported-fallback',
    values:{quote:'private details',...values}},{id:'summary',kind:'summary'}]});
  if(hide)files.set(prefix+'preferences/'+book+'.json',{handle:false});
 };
 const bucket={
  async list({prefix,cursor}){
   assert.equal(prefix,base);
   const keys=[...files.keys()],start=Number(cursor||0);
   return {objects:keys.slice(start,start+2).map(key=>({key})),cursor:String(start+2),truncated:start+2<keys.length};
  },
  async get(key){return files.has(key)?{json:async()=>files.get(key)}:null}
 };
 return {files,add,bucket};
}

test('public roster uses X identities, a closed title vocabulary and one row per creator, oldest first',async()=>{
 const {add,bucket}=savedLibrary();
 add('user_second');add('user_first',{created:'2026-12-01'});
 add('user_first',{kind:'fomo-repeat'});add('user_history',{hide:true});add('user_fail',{state:'failed'});
 add('local-preview');add('user_unknown');
 const result=await readYearbook(bucket,{getUserList:async({userId})=>{
  assert.deepEqual(userId.sort(),['user_first','user_second','user_unknown']);
  return {data:[identity('user_second','beta'),identity('user_first','alpha'),identity('user_unused','other')]};
 }});
 assert.deepEqual(result,[
  {number:1,handle:'alpha',title:'The Regular',avatarUrl:'https://img.clerk.com/example'},
  {number:2,handle:'beta',title:'The Caller',avatarUrl:'https://img.clerk.com/example'}
 ]);
});
test('missing and unverified accounts stay out and untrusted avatar URLs are discarded',async()=>{
 const {add,bucket}=savedLibrary();
 const data=Array.from({length:6},(_,i)=>identity('user_'+i,'name'+i));
 data.forEach(user=>add(user.id));
 data[0].externalAccounts[0].verification=null;
 data[1].externalAccounts[0].provider='oauth_google';
 data[2].externalAccounts[0].imageUrl='https://img.clerk.com.fake.test/private';
 data[3].banned=true;
 data[4].externalAccounts[0].username='not valid!';
 data[5].externalAccounts=[];
 assert.deepEqual(await readYearbook(bucket,{getUserList:async()=>({data})}),[{number:1,handle:'name2',title:'The Caller',avatarUrl:null}]);
});
test('an empty book never asks Clerk for all users',async()=>{
 const {bucket}=savedLibrary();
 assert.deepEqual(await readYearbook(bucket,{getUserList:()=>assert.fail('unscoped request')}),[]);
});

test('roster retitles saved editions and respects chapter selection without returning evidence',async()=>{
 const {add,bucket,files}=savedLibrary();
 add('user_lifer',{kind:'conviction',state:'supported-fallback',values:{holding_seconds_in_period:324*86400}});
 add('user_voice',{kind:'fomo-thesis',values:{likes:1},stats:{tokens:28}});
 const users={getUserList:async()=>({data:[identity('user_lifer','one'),identity('user_voice','two')]})};
 const rows=await readYearbook(bucket,users);
 assert.deepEqual(rows.map(r=>r.title),['The Lifer','The Voice']);
 assert.doesNotMatch(JSON.stringify(rows),/SECRET|private details|holding_seconds|likes|stats/);
 const file=[...files.keys()].find(k=>k.includes('user_voice/wraps/'));
 files.set(file.replace('/wraps/','/preferences/'),{handle:true,cards:['cover','summary']});
 assert.equal((await readYearbook(bucket,users))[1].title,'The Explorer');
});
