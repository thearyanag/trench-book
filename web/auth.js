// Clerk's browser SDK owns OAuth, session refresh and the account menu.
// Only the publishable key comes from the app; secret keys stay on the server.
let clerk=null,clerkEnabled=false;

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

export async function startAuthentication({onSignedIn,onSignedOut}) {
 const screen=document.getElementById('auth-screen'),status=document.getElementById('auth-status');
 const controls=document.getElementById('account-controls'),userButton=document.getElementById('account-user-button');
 const signIn=document.getElementById('clerk-sign-in');
 let previous,authMounted=null,userMounted=false;
 const unmountAuth=()=>{
  if(authMounted==='sign-up')clerk.unmountSignUp(signIn);
  if(authMounted==='sign-in')clerk.unmountSignIn(signIn);
  authMounted=null;
 };
 const fail=error=>{
  onSignedOut();screen.hidden=false;document.body.classList.add('auth-signed-out');
  status.textContent=error.message||'Sign-in could not connect. Please retry.';
  document.getElementById('auth-retry').hidden=false;
 };
 document.getElementById('auth-retry').addEventListener('click',()=>location.reload());
 try{
  const response=await fetch('/api/auth/config');
  // Standalone loopback readers and older password-protected previews have no
  // Clerk config endpoint. Their existing access model still applies.
  if(response.status===404){await onSignedIn();return;}
  if(!response.ok)throw Error('Sign-in is temporarily unavailable. Please retry.');
  const config=await response.json();
  if(config.provider!=='clerk'){await onSignedIn();return;}
  const origin=new URL(config.frontendOrigin);
  if(origin.protocol!=='https:'||origin.pathname!=='/'||origin.search||origin.hash)throw Error('Invalid sign-in configuration');
  clerkEnabled=true;screen.hidden=false;document.body.classList.add('auth-signed-out');
  status.textContent='Connecting to X sign-in…';
  await script(origin.origin+'/npm/@clerk/ui@1/dist/ui.browser.js');
  await script(origin.origin+'/npm/@clerk/clerk-js@6/dist/clerk.browser.js',{'data-clerk-publishable-key':config.publishableKey});
  clerk=window.Clerk;
  await clerk.load({ui:{ClerkUI:window.__internal_ClerkUICtor},signInUrl:'/sign-in',signUpUrl:'/sign-up',
   signInFallbackRedirectUrl:'/',signUpFallbackRedirectUrl:'/',
   appearance:{variables:{colorPrimary:'#00E878',colorBackground:'#111114',colorText:'#F2EFE9',colorInputBackground:'#1A1A1E',
    colorInputText:'#F2EFE9',borderRadius:'4px',fontFamily:'"Trenchbook Sans", sans-serif'},
    elements:{cardBox:{boxShadow:'none'},card:{boxShadow:'none',border:'1px solid #303036'}}}});
  async function changed(){
   const id=clerk.session?.id||null;
   if(id===previous)return;previous=id;
   if(!id){
    onSignedOut();screen.hidden=false;controls.hidden=true;document.body.classList.add('auth-signed-out');
    if(userMounted){clerk.unmountUserButton(userButton);userMounted=false;}
    if(!authMounted){
     authMounted=location.pathname==='/sign-up'?'sign-up':'sign-in';
     if(authMounted==='sign-up')clerk.mountSignUp(signIn,{routing:'hash',forceRedirectUrl:'/',signInForceRedirectUrl:'/'});
     else clerk.mountSignIn(signIn,{routing:'hash',forceRedirectUrl:'/',signUpForceRedirectUrl:'/'});
    }
    status.textContent='Continue with your X account.';
    return;
   }
   const checked=await authFetch('/api/auth/session');
   if(!checked.ok)throw Error('Your sign-in could not be verified. Please retry.');
   const account=await checked.json();
   unmountAuth();
   if(!userMounted){clerk.mountUserButton(userButton,{afterSignOutUrl:'/'});userMounted=true;}
   controls.hidden=false;screen.hidden=true;document.body.classList.remove('auth-signed-out');
   document.getElementById('account-access').textContent=account.isAdmin?'ADMIN':'SIGNED IN';
   await onSignedIn();
  }
  clerk.addListener(()=>{void changed().catch(fail);});
  await changed();
 }catch(error){fail(error);}
}
