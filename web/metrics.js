import {authFetch} from './auth.js';

// Only send a fixed category. Never send a referrer URL, route, handle or ID.
export function referral(referrer){
 let host;
 try{host=new URL(referrer).hostname.toLowerCase()}catch{return 'direct_or_unknown'}
 if(host==='trenchbook.fun')return 'internal';
 const under=name=>host===name||host.endsWith('.'+name);
 if(['x.com','twitter.com','t.co'].some(under))return 'x';
 if(['t.me','telegram.org'].some(under))return 'telegram';
 if(['discord.com','discord.gg'].some(under))return 'discord';
 if(['google.com','google.co.in','bing.com','duckduckgo.com'].some(under))return 'search';
 return 'other';
}

function send(event,headers={}){
 if(location.hostname!=='trenchbook.fun')return;
 const options={method:'POST',keepalive:true,referrerPolicy:'no-referrer',credentials:'omit',
  headers:{'X-Trenchbook-Event':event,...headers}};
 const request=event==='page_view'?fetch('/_visit',options):authFetch('/api/me/event',options);
 void request.catch(()=>{}); // Sharing and playback never wait for measurement.
}

export function trackPage(){
 if(['/sso-callback','/sign-in','/sign-up'].includes(location.pathname))return;
 function visible(){
  if(document.visibilityState!=='visible')return;
  document.removeEventListener('visibilitychange',visible);
  send('page_view',{'X-Trenchbook-Source':referral(document.referrer),
   'X-Trenchbook-Screen':matchMedia('(max-width: 760px)').matches?'narrow':'wide'});
 }
 document.addEventListener('visibilitychange',visible);
 visible();
}

export function trackAction(event){
 send(event);
}

// A focus change or another render of the same card is still one view.
export function recapTracker(record){
 let counted=false;
 return (onRecap,visible)=>{
  if(!onRecap)counted=false;
  else if(visible&&!counted){counted=true;record('recap_view')}
 };
}
