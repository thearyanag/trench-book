import {createClerkClient} from '@clerk/backend';
import {editionTitle} from '../../../web/edition-title.js';
import {STATE_PREFIX} from './policy.mjs';

const prefix=STATE_PREFIX+'.cache/library/';

function identity(user){
 if(!user||user.banned||user.locked||user.deprovisioned)return null;
 const external=user.externalAccounts?.find(account=>
  ['oauth_x','oauth_twitter'].includes(account.provider)&&account.verification?.status==='verified');
 if(!external||!/^[_a-zA-Z0-9]{1,15}$/.test(external.username||''))return null;
 // Only the verified X identity belongs to the creator. A submitted profile may
 // be someone else's and can never be used as the fallback here.
 const image=external.imageUrl||user.imageUrl;
 const avatarUrl=/^https:\/\/img\.clerk\.com\/[A-Za-z0-9._~%/=-]+$/.test(image||'')?image:null;
 return {handle:external.username,avatarUrl};
}

async function readEdition(bucket,owner,keys){
 const base=prefix+owner+'/';
 const index=await bucket.get(base+'index.json');
 if(!index)return null;
 const rows=(await index.json()).wraps;
 if(!Array.isArray(rows)||!rows.length)return null;
 const latest=rows[0];
 if(!/^book-[0-9a-f]{32}$/.test(latest?.id||''))return null;
 const path=base+'wraps/'+latest.id+'.json';
 const prefs=base+'preferences/'+latest.id+'.json';
 if(!keys.has(path))return null;
 const file=await bucket.get(path);
 if(!file)return null;
 const model=await file.json();
 if(model.id!==latest.id||!model.snapshotId||model.snapshotId!==latest.snapshotId||
   !['curated','supported-fallback'].includes(model.editorial?.status)||!Array.isArray(model.cards))return null;
 let selected=model.defaultSelection;
 if(keys.has(prefs)){
  const saved=await bucket.get(prefs);
  if(!saved)return null;
  const settings=await saved.json();
  if(settings?.handle!==true)return null;
  selected=settings.cards;
 }
 if(!Array.isArray(selected)||!selected.includes('summary')||!selected.includes('cover'))return null;
 const first=Date.parse(rows.at(-1)?.createdAt);
 if(!Number.isFinite(first))return null;
 return {first,title:editionTitle(model.cards.filter(card=>selected.includes(card.id)),model.stats)};
}

// Read the existing published library indexes, including editions saved before
// the directory shipped. No second write is required when a job completes.
export async function readYearbook(bucket,users){
 const owners=[],keys=new Set();
 let cursor;
 do{
  const page=await bucket.list({prefix,cursor,limit:1000});
  for(const {key} of page.objects){
   const name=key.slice(prefix.length);
   const index=/^(user_[A-Za-z0-9]+)\/index\.json$/.exec(name);
   if(index)owners.push(index[1]);
   else if(/^user_[A-Za-z0-9]+\/(wraps|preferences)\/book-[0-9a-f]{32}\.json$/.test(name))keys.add(key);
  }
  cursor=page.truncated?page.cursor:undefined;
 }while(cursor);

 const editions=[];
 for(let i=0;i<owners.length;i+=6){
  const batch=await Promise.all(owners.slice(i,i+6).map(async owner=>{
   try{
    const entry=await readEdition(bucket,owner,keys);
    return entry?{owner,...entry}:null;
   }catch(error){
    if(error instanceof SyntaxError)return null;
    throw error;
   }
  }));
  editions.push(...batch.filter(Boolean));
 }
 editions.sort((a,b)=>a.first-b.first||a.owner.localeCompare(b.owner));
 const members=[],seen=new Set();
 for(let i=0;i<editions.length;i+=50){
  const group=editions.slice(i,i+50);
  const {data}=await users.getUserList({userId:group.map(row=>row.owner),limit:group.length});
  const byId=new Map(data.map(user=>[user.id,user]));
  for(const {owner,title} of group){
   const profile=identity(byId.get(owner));
   if(!profile||seen.has(profile.handle.toLowerCase()))continue;
   seen.add(profile.handle.toLowerCase());
   members.push({...profile,title,number:members.length+1});
  }
 }
 return members;
}

export function directoryCache(){
 let cached,expires=0,pending;
 return async env=>{
  if(cached&&Date.now()<expires)return cached;
  if(!pending){
   const {users}=createClerkClient({secretKey:env.CLERK_SECRET_KEY,publishableKey:env.CLERK_PUBLISHABLE_KEY});
   pending=readYearbook(env.STATE,users).then(rows=>{
    cached=rows;expires=Date.now()+30000;return rows;
   }).finally(()=>{pending=null});
  }
  return pending;
 };
}
