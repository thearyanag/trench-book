import {test} from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync,createSign} from 'node:crypto';
import {clerkOrigin,clerkPrincipal,isPrivateRoute,localBackend,publicAuthConfig,requiresAdmin,backendRequest,authCsp} from '../src/clerk-auth.mjs';

const {privateKey,publicKey}=generateKeyPairSync('rsa',{modulusLength:3072});
const jwtKey=publicKey.export({type:'spki',format:'pem'});
const frontend='auth-test.clerk.accounts.dev';
const pk='pk_test_'+Buffer.from(frontend+'$').toString('base64url');
const origin='http://localhost:8787';
// The SDK requires a secret key even when verification uses a local public key.
// This placeholder never leaves the test process; no Clerk API is called.
const env={AUTH_PROVIDER:'clerk',CLERK_PUBLISHABLE_KEY:pk,CLERK_SECRET_KEY:'sk_test_local_fixture',
 CLERK_JWT_KEY:jwtKey,CLERK_ADMIN_USER_IDS:'user_owner'};
function jwt(overrides={},key=privateKey){
 const now=Math.floor(Date.now()/1000);
 const encode=value=>Buffer.from(JSON.stringify(value)).toString('base64url');
 const body=encode({alg:'RS256',kid:'test-signing-key',typ:'JWT',cat:'cl_B7d4PD111AAA'})+'.'+encode({iss:'https://'+frontend,azp:origin,
  sub:'user_reader',sid:'sess_reader',iat:now,nbf:now-1,exp:now+60,...overrides});
 const sign=createSign('RSA-SHA256');sign.update(body);sign.end();
 return body+'.'+sign.sign(key).toString('base64url');
}
const req=token=>new Request(origin+'/api/wraps',{headers:{Authorization:'Bearer '+token}});

test('public auth configuration never returns a secret or admin allowlist',()=>{
 assert.equal(clerkOrigin(pk),'https://'+frontend);
 const config=publicAuthConfig({...env,CLERK_SECRET_KEY:'do-not-return'});
 assert.equal(config.provider,'clerk');
 assert.equal(JSON.stringify(config).includes('do-not-return'),false);
 assert.equal(JSON.stringify(config).includes('user_owner'),false);
 assert.throws(()=>publicAuthConfig({...env,AUTH_PROVIDER:'basic'}));
 for(const value of ['bad','pk_test_'+Buffer.from('https://evil.example/$').toString('base64url')])assert.throws(()=>clerkOrigin(value));
});

test('Basic credentials cannot authenticate and production origins are explicitly allowed',async()=>{
 const basic=new Request(origin+'/api/wraps',{headers:{Authorization:'Basic '+btoa('baglore:old-password')}});
 assert.equal(await clerkPrincipal(basic,{...env,PREVIEW_PASSWORD:'old-password'}),null);
 const configured={...env,CLERK_AUTHORIZED_PARTIES:origin};
 assert.equal((await clerkPrincipal(req(jwt()),configured)).userId,'user_reader');
 const foreign=new Request('https://another-app.example/api/wraps',{headers:{Authorization:'Bearer '+jwt({azp:'https://another-app.example'})}});
 assert.equal(await clerkPrincipal(foreign,configured),null);
});

test('real signed Clerk sessions distinguish readers from explicitly enrolled admins',async()=>{
 const reader=await clerkPrincipal(req(jwt()),env);
 assert.equal(reader.userId,'user_reader');assert.equal(reader.isAdmin,false);
 const owner=await clerkPrincipal(req(jwt({sub:'user_owner'})),env);
 assert.equal(owner.isAdmin,true);
 const noAllowlist=await clerkPrincipal(req(jwt({sub:'user_owner'})),{...env,CLERK_ADMIN_USER_IDS:''});
 assert.equal(noAllowlist.isAdmin,false);
});

test('expired, foreign-origin, foreign-issuer and tampered sessions are rejected',async()=>{
 for(const token of [jwt({exp:Math.floor(Date.now()/1000)-120}),jwt({azp:'https://evil.example'}),
  jwt({iss:'https://different.clerk.accounts.dev'}),jwt().slice(0,-8)+'tampered']){
  let identity=null;try{identity=await clerkPrincipal(req(token),env);}catch{}
  assert.equal(identity,null);
 }
});

test('private API and operator routes remain protected while login assets can load',()=>{
 assert.equal(isPrivateRoute('/api/wraps'),true);assert.equal(isPrivateRoute('/__ops/restart'),true);
 assert.equal(isPrivateRoute('/api/auth/config'),false);assert.equal(isPrivateRoute('/auth.js'),false);
 assert.equal(requiresAdmin('/__ops/access','POST'),true);
 assert.equal(requiresAdmin('/api/ingestion/jobs','POST'),true);
 assert.equal(requiresAdmin('/api/exports','POST'),false);
});

test('local auth proxy cannot be used from a deployed origin or with an external target',()=>{
 const local={LOCAL_BACKEND_ORIGIN:'http://127.0.0.1:8766'};
 const forwarded=localBackend(new Request(origin+'/api/exports',{method:'POST',headers:{Origin:origin,
  Authorization:'Bearer private-session',Cookie:'private-cookie'},body:'{}'}),local);
 assert.equal(new URL(forwarded.url).origin,local.LOCAL_BACKEND_ORIGIN);
 assert.equal(forwarded.headers.get('Authorization'),null);assert.equal(forwarded.headers.get('Cookie'),null);
 assert.equal(forwarded.headers.get('Origin'),local.LOCAL_BACKEND_ORIGIN);
 assert.equal(forwarded.headers.get('X-Trenchbook-Gateway'),'1');
 assert.equal(forwarded.headers.get('X-Trenchbook-User'),null);
 assert.throws(()=>localBackend(new Request('https://trenchbook.example/'),local));
 assert.throws(()=>localBackend(new Request(origin+'/'),{LOCAL_BACKEND_ORIGIN:'https://evil.example'}));
 assert.throws(()=>localBackend(new Request(origin+'/api/exports',{method:'POST',headers:{Origin:'https://evil.example'}}),local));
});


test('requester headers are overwritten from verified sessions, with no admin grant',()=>{
 const spoofed=new Request(origin+'/api/me/jobs',{headers:{'X-Trenchbook-User':'user_victim','X-Trenchbook-Generation':'1','X-Trenchbook-Gateway':'1'}});
 const reader={userId:'user_reader',isAdmin:false};
 const trusted=backendRequest(spoofed,reader,true);
 assert.equal(trusted.headers.get('X-Trenchbook-User'),'user_reader');
 assert.equal(trusted.headers.get('X-Trenchbook-Generation'),'1');
 assert.equal(trusted.headers.get('X-Trenchbook-Gateway'),null);
 assert.equal(reader.isAdmin,false);
 assert.equal(backendRequest(spoofed,reader,false).headers.get('X-Trenchbook-Generation'),'0');
 assert.equal(backendRequest(spoofed,null,true).headers.get('X-Trenchbook-User'),null);
 for(const path of ['/api/me','/api/me/jobs','/api/me/exports','/api/me/wraps/book-test/preferences']){
  assert.equal(isPrivateRoute(path),true);assert.equal(requiresAdmin(path,'POST'),false);
 }
 assert.equal(requiresAdmin('/api/ingestion/jobs/private','GET'),true);
});

test('backend release headers come from the invoking Worker, not the client',()=>{
 const spoofed=new Request(origin+'/health',{headers:{'X-Trenchbook-Release':'client-version'}});
 assert.equal(backendRequest(spoofed,null,false).headers.get('X-Trenchbook-Release'),null);
 assert.equal(backendRequest(spoofed,null,false,'worker-version').headers.get('X-Trenchbook-Release'),'worker-version');
});


test('only the image policy allows the X profile image path',()=>{
 const directives=authCsp(env).split(';').map(value=>value.trim());
 assert.deepEqual(directives.filter(value=>value.includes('twimg.com')),[
  "img-src 'self' data: blob: https://img.clerk.com https://pbs.twimg.com/profile_images/"
 ]);
});

test('authenticated media previews allow local blobs without opening remote media sources',()=>{
 const policy=authCsp(env);
 assert.ok(policy.includes("media-src 'self' blob:"));
 assert.ok(policy.includes("object-src 'none'"));
 assert.ok(policy.includes("frame-ancestors 'self'"));
});


test('verified identity forwarding preserves a creation request body through the local proxy',async()=>{
 const input={fomo:'reader',requestKey:'test-id'};
 const source=new Request(origin+'/api/me/jobs',{method:'POST',headers:{Origin:origin,'Content-Type':'application/json','X-Trenchbook-User':'user_victim'},body:JSON.stringify(input)});
 const request=localBackend(backendRequest(source,{userId:'user_reader'},true),{LOCAL_BACKEND_ORIGIN:'http://127.0.0.1:8766'});
 assert.deepEqual(await request.json(),input);
 assert.equal(request.headers.get('X-Trenchbook-User'),'user_reader');
 assert.equal(request.headers.get('X-Trenchbook-Generation'),'1');
 assert.equal(request.headers.get('X-Trenchbook-Gateway'),'1');
});
