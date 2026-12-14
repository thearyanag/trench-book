import {createClerkClient} from '@clerk/backend';

export function clerkOrigin(publishableKey) {
  if(typeof publishableKey!=='string'||!/^pk_(test|live)_[A-Za-z0-9_-]+$/.test(publishableKey))throw Error('Clerk publishable key is not configured');
  const encoded=publishableKey.split('_')[2].replace(/-/g,'+').replace(/_/g,'/');
  const host=atob(encoded+'='.repeat((4-encoded.length%4)%4));
  if(!host.endsWith('$')||!/^([a-z0-9-]+\.)+[a-z0-9-]+\$$/i.test(host))throw Error('Invalid Clerk frontend domain');
  return 'https://'+host.slice(0,-1);
}

export const usesClerk=env=>env.AUTH_PROVIDER==='clerk';

export function publicAuthConfig(env) {
  if(!usesClerk(env))throw Error('Clerk authentication is not configured');
  return {provider:'clerk',publishableKey:env.CLERK_PUBLISHABLE_KEY,
    frontendOrigin:clerkOrigin(env.CLERK_PUBLISHABLE_KEY),development:env.CLERK_PUBLISHABLE_KEY.startsWith('pk_test_')};
}

export async function clerkPrincipal(request,env) {
  const origin=new URL(request.url).origin;
  const authorizedParties=(env.CLERK_AUTHORIZED_PARTIES||origin).split(',').map(x=>x.trim()).filter(Boolean);
  if(!authorizedParties.includes(origin))return null;
  const issuer=clerkOrigin(env.CLERK_PUBLISHABLE_KEY);
  const client=createClerkClient({publishableKey:env.CLERK_PUBLISHABLE_KEY,secretKey:env.CLERK_SECRET_KEY,
    ...(env.CLERK_JWT_KEY?{jwtKey:env.CLERK_JWT_KEY}:{})});
  const result=await client.authenticateRequest(request,{acceptsToken:'session_token',
    authorizedParties,issuer});
  if(!result.isSignedIn)return null;
  const auth=result.toAuth();
  if(!auth?.userId||!auth.sessionId)return null;
  const admins=new Set((env.CLERK_ADMIN_USER_IDS||'').split(',').map(x=>x.trim()).filter(Boolean));
  return {userId:auth.userId,sessionId:auth.sessionId,isAdmin:admins.has(auth.userId)};
}

export function requiresAdmin(path,method) {
  return path.startsWith('/__ops/')||path.startsWith('/api/ingestion/');
}

export function backendRequest(request, principal, generationEnabled, versionId = '') {
  const headers=new Headers(request.headers);
  headers.delete('X-Trenchbook-User');headers.delete('X-Trenchbook-Generation');
  headers.delete('X-Trenchbook-Gateway');
  headers.delete('X-Trenchbook-Release');
  if(versionId)headers.set('X-Trenchbook-Release',versionId);
  if(principal?.userId)headers.set('X-Trenchbook-User',principal.userId);
  headers.set('X-Trenchbook-Generation',principal&&generationEnabled?'1':'0');
  return new Request(request,{headers});
}

export function isPrivateRoute(path) {
  return path.startsWith('/api/')&&path!=='/api/auth/config'||path.startsWith('/__ops/');
}

export function authCsp(env) {
  const origin=clerkOrigin(env.CLERK_PUBLISHABLE_KEY);
  return "default-src 'self'; script-src 'self' "+origin+" https://challenges.cloudflare.com https://*.protect.clerk.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://img.clerk.com https://pbs.twimg.com/profile_images/; media-src 'self' blob:; font-src 'self' data:; connect-src 'self' "+origin+" https://*.protect.clerk.com:*; frame-src "+origin+" https://challenges.cloudflare.com https://*.protect.clerk.com; worker-src 'self' blob:; object-src 'none'; frame-ancestors 'self'";
}

export function localBackend(request,env) {
  if(!env.LOCAL_BACKEND_ORIGIN)return null;
  const source=new URL(request.url),target=new URL(env.LOCAL_BACKEND_ORIGIN);
  const loopback=url=>url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname);
  // This escape hatch is usable only by a local development Worker.
  if(!loopback(source)||!loopback(target)||target.pathname!=='/'||target.search||target.username||target.password)throw Error('Local backend proxy requires loopback origins');
  if(!['GET','HEAD'].includes(request.method)&&request.headers.get('Origin')!==source.origin)throw Error('Use a same-origin request');
  target.pathname=['/sign-in','/sign-up','/sso-callback'].includes(source.pathname)?'/':source.pathname;
  target.search=source.search;
  const headers=new Headers(request.headers);
  headers.delete('Authorization');headers.delete('Cookie');
  headers.set('Host',target.host);
  // Routing marker only: user identity is still supplied from the verified session.
  headers.set('X-Trenchbook-Gateway','1');
  headers.delete('X-Baglore-Host');
  if(request.headers.has('Origin'))headers.set('Origin',target.origin);
  return new Request(new Request(target,request),{headers,redirect:'manual'});
}
