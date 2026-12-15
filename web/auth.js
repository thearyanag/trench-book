import {publicPage} from './entry-route.js';
// Clerk's browser SDK owns OAuth, session refresh and the account menu.
// Only the publishable key comes from the app; secret keys stay on the server.
let clerk=null,clerkEnabled=false;

export function signInWithX(){
 if(!clerk?.client?.signIn||clerk.session)throw Error('X sign-in is unavailable.');
 return clerk.client.signIn.authenticateWithRedirect({
  strategy:'oauth_x',redirectUrl:'/sso-callback',redirectUrlComplete:'/create'
 });
}

const gateChrome={background:'transparent',border:'none',boxShadow:'none'};
const gateAppearance={
 elements:{
  cardBox:{...gateChrome,padding:0,width:'100%'},
  card:{...gateChrome,padding:0,width:'100%'},
  footer:gateChrome,
  footerAction:gateChrome,
  socialButtonsBlockButton:{backgroundColor:'#00E878',color:'#09090B',borderRadius:'2px'}
 }
};

export async function authFetch(path,options={}) {
 const target=new URL(path,location.href);
 if(target.origin!==location.origin)throw Error('Authenticated requests must stay on this app');
 const headers=new Headers(options.headers);
 if(clerkEnabled){
  const token=await clerk?.session?.getToken();
  if(!token)throw Error('Sign in with X to continue');
  headers.set('Authorization','Bearer '+token);
 }
 return fetch(target,{...options,headers,credentials:'same-origin'});
}

function script(src,attributes={}) {
 return new Promise((resolve,reject)=>{
  const node=document.createElement('script');node.src=src;node.async=true;node.crossOrigin='anonymous';
  for(const [key,value] of Object.entries(attributes))node.setAttribute(key,value);
  node.onload=resolve;node.onerror=()=>reject(Error('The sign-in service could not load. Please retry.'));
  document.head.append(node);
 });
}

export async function startAuthentication({onSignedIn,onSignedOut,onCreate}) {
 const screen=document.getElementById('auth-screen'),status=document.getElementById('auth-status');
 const callback=document.getElementById('x-callback');
 callback.hidden=location.pathname!=='/sso-callback';
 const controls=document.getElementById('account-controls'),userButton=document.getElementById('account-user-button');
 const signIn=document.getElementById('clerk-sign-in'),placeholder=document.getElementById('auth-placeholder');
 const retry=document.getElementById('auth-retry');
 let previous,authMounted=null,userMounted=false;
 const finishLoading=()=>{
  mounted.disconnect();
  placeholder.hidden=true;
  signIn.removeAttribute('aria-busy');
  status.textContent='';
 };
 const mounted=new MutationObserver(()=>{
  if(signIn.querySelector('.cl-cardBox'))finishLoading();
 });
 const unmountAuth=()=>{
  finishLoading();
  if(authMounted==='sign-up')clerk.unmountSignUp(signIn);
  if(authMounted==='sign-in')clerk.unmountSignIn(signIn);
  authMounted=null;
 };
 const fail=error=>{
  if(!callback.hidden){
   callback.querySelector('[role="status"]').textContent='X sign-in didn’t finish. Return to the yearbook to try again.';
   return;
  }
  onSignedOut();screen.hidden=publicPage(location.pathname);document.body.classList.add('auth-signed-out');
  finishLoading();
  status.classList.remove('sr-only');
  status.textContent=error.message||'Sign-in could not connect. Please retry.';
  retry.hidden=false;
 };
 retry.addEventListener('click',()=>location.reload());
 try{
  const response=await fetch('/api/auth/config');
  if(!response.ok)throw Error('Sign-in is temporarily unavailable. Please retry.');
  const config=await response.json();
  if(config.provider==='gateway'){
   const target=new URL(config.origin);
   if(target.origin===location.origin||!['http:','https:'].includes(target.protocol))throw Error('Open Trenchbook through its sign-in gateway.');
   target.pathname=location.pathname;target.search=location.search;target.hash=location.hash;
   location.replace(target.href);return;
  }
  if(config.provider==='none'&&config.localPreview===true){callback.hidden=true;await onSignedIn({localPreview:true});return;}
  if(config.provider!=='clerk')throw Error('X sign-in is not configured. Please retry.');
  const origin=new URL(config.frontendOrigin);
  if(origin.protocol!=='https:'||origin.pathname!=='/'||origin.search||origin.hash)throw Error('Invalid sign-in configuration');
  // Wait for the session check before showing a gate, including on the return from X.
  clerkEnabled=true;document.body.classList.add('auth-signed-out');
  placeholder.hidden=false;
  signIn.setAttribute('aria-busy','true');
  status.textContent='Connecting to X sign-in…';
  await script(origin.origin+'/npm/@clerk/ui@1/dist/ui.browser.js');
  await script(origin.origin+'/npm/@clerk/clerk-js@6/dist/clerk.browser.js',{'data-clerk-publishable-key':config.publishableKey});
  clerk=window.Clerk;
  await clerk.load({ui:{ClerkUI:window.__internal_ClerkUICtor},signInUrl:'/sign-in',signUpUrl:'/sign-up',
   signInFallbackRedirectUrl:'/create',signUpFallbackRedirectUrl:'/create',
   localization:{socialButtonsBlockButton:'Continue with X'},
   appearance:{variables:{colorPrimary:'#00E878',colorBackground:'#111114',colorText:'#F2EFE9',colorInputBackground:'#1A1A1E',
    colorInputText:'#F2EFE9',borderRadius:'4px',fontFamily:'"Trenchbook Sans", sans-serif'},
    elements:{cardBox:{boxShadow:'none'},card:{boxShadow:'none',border:'1px solid #303036'}},
    signIn:gateAppearance,signUp:gateAppearance}});
  if(!callback.hidden){
   await clerk.handleRedirectCallback({
    signInUrl:'/sign-in',signUpUrl:'/sign-up',
    signInForceRedirectUrl:'/create',signUpForceRedirectUrl:'/create'
   });
   return;
  }
  async function changed(){
   const id=clerk.session?.id||null;
   if(id===previous)return;
   const directCreate=previous===undefined&&location.pathname==='/create';
   previous=id;
   if(!id){
    // A new tab can enter /create without the yearbook click handler.
    // Back from X should return to the class instead of starting OAuth again.
    if(directCreate)history.replaceState(null,'','/class');
    onSignedOut();screen.hidden=publicPage(location.pathname);controls.hidden=true;document.body.classList.add('auth-signed-out');
    if(userMounted){clerk.unmountUserButton(userButton);userMounted=false;}
    if(directCreate){void onCreate();return;}
    if(screen.hidden)return;
    if(!authMounted){
     mounted.observe(signIn,{childList:true,subtree:true});
     authMounted=location.pathname==='/sign-up'?'sign-up':'sign-in';
     if(authMounted==='sign-up')clerk.mountSignUp(signIn,{routing:'hash',forceRedirectUrl:'/create',signInForceRedirectUrl:'/create'});
     else clerk.mountSignIn(signIn,{routing:'hash',withSignUp:true,forceRedirectUrl:'/create',signUpForceRedirectUrl:'/create'});
    }
    return;
   }
   const checked=await authFetch('/api/auth/session');
   if(!checked.ok)throw Error('Your sign-in could not be verified. Please retry.');
   const account=await checked.json();
   unmountAuth();
   if(!userMounted){clerk.mountUserButton(userButton,{afterSignOutUrl:'/'});userMounted=true;}
   controls.hidden=false;screen.hidden=true;document.body.classList.remove('auth-signed-out');
   document.getElementById('account-access').textContent=account.isAdmin?'ADMIN':'SIGNED IN';
   const external=clerk.user?.externalAccounts?.find(item=>item.provider==='oauth_x'||item.provider==='oauth_twitter');
   await onSignedIn({...account,displayName:clerk.user?.fullName||clerk.user?.username||'',handle:external?.username||clerk.user?.username||'',avatarUrl:clerk.user?.imageUrl||''});
  }
  await changed();
  clerk.addListener(()=>{void changed().catch(fail);});
 }catch(error){fail(error);}
}
