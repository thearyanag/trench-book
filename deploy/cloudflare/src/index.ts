/// <reference types="vite/client" />
import { DurableObject, WorkerEntrypoint } from 'cloudflare:workers';
import { allowedFile, MAX_FILE, STATE_PREFIX } from './policy.mjs';
import {authCsp,backendRequest,clerkPrincipal,isPrivateRoute,localBackend,publicAuthConfig,requiresAdmin,usesClerk} from './clerk-auth.mjs';
import {containerReleaseLabels,reconcileContainerImage} from './container-lifecycle.mjs';
import {recoveryCommand} from './recovery.mjs';
import {directoryCache} from './yearbook.mjs';
import {browserMetric,savedJobMetric} from './metrics.mjs';
import {publicPage} from '../../../web/entry-route.js';
import publicHtml from '../../../web/index.html?raw';
import previewJpeg from '../../../web/assets/social/trenchbook-class-of-2026-v2.jpg?inline';

const PORT = 8080;
const yearbook = directoryCache();
const previewPath = '/assets/social/trenchbook-class-of-2026-v2.jpg';
let previewBytes: Uint8Array<ArrayBuffer> | undefined;

// Link crawlers need the HTML and picture even while the Python app is restoring state.
function publicAsset(path: string, method: string): Response | null {
  if (method !== 'GET' && method !== 'HEAD') return null;
  if (publicPage(path)) {
    return new Response(method === 'HEAD' ? null : publicHtml, {
      headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' },
    });
  }
  if (path !== previewPath) return null;
  previewBytes ??= Uint8Array.from(atob(previewJpeg.split(',')[1]), char => char.charCodeAt(0));
  return new Response(method === 'HEAD' ? null : previewBytes, {
    headers: { 'Content-Type': 'image/jpeg', 'Cache-Control': 'public, max-age=31536000, immutable' },
  });
}
const IDLE_MS = 2 * 60_000;
function containerEnv(env: Env, origin: string, versionId = ''): Record<string, string> {
  return {
    COINGECKO_API_KEY: env.COINGECKO_API_KEY,
    PERPLEXITY_API_KEY: env.PERPLEXITY_API_KEY,
    PUMP_COOKIE: env.PUMP_COOKIE,
    PUMP_USER_AGENT: env.PUMP_USER_AGENT,
    FOMO_COOKIE: env.FOMO_COOKIE,
    FOMO_USER_AGENT: env.FOMO_USER_AGENT,
    BAGLORE_SECRET_ENV: '1',
    BAGLORE_DURABLE_STORAGE: '1',
    BAGLORE_PUBLIC_ORIGIN: origin,
    TRENCHBOOK_RELEASE: versionId,
  };
}
const json = (value: unknown, status = 200) => Response.json(value, {
  status, headers: { 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' },
});

// This export is reached only by the container's virtual outbound hostname.
// It has no public route and passes no Cloudflare account credentials to Python.
export class StateGateway extends WorkerEntrypoint<Env> {
  async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);
    if (url.hostname !== 'baglore.storage') return json({ error: 'Unknown storage host' }, 403);
    if (url.pathname === '/files' && request.method === 'GET') {
      const cursor = url.searchParams.get('cursor') || undefined;
      const page = await this.env.STATE.list({ prefix: STATE_PREFIX, cursor, limit: 200 });
      return json({ keys: page.objects.map(o => o.key.slice(STATE_PREFIX.length)),
        cursor: page.truncated ? page.cursor : null });
    }
    let key: string;
    try { key = decodeURIComponent(url.pathname.slice('/files/'.length)); }
    catch { return json({ error: 'Invalid storage path' }, 400); }
    if (!url.pathname.startsWith('/files/') || !allowedFile(key)) return json({ error: 'Unsupported storage file' }, 400);
    if (request.method === 'GET') {
      const object = await this.env.STATE.get(STATE_PREFIX + key);
      return new Response(object?.body ?? null, {
        status: object ? 200 : 404, headers: { 'Cache-Control': 'no-store' },
      });
    }
    if (request.method === 'PUT') {
      const length = Number(request.headers.get('Content-Length'));
      if (!request.headers.has('Content-Length') || !Number.isSafeInteger(length) || length < 0 || length > MAX_FILE) {
        return json({ error: 'Invalid durable file size' }, 413);
      }
      // Keep large uploads streaming. Only buffer small job records, and
      // pass a known-length body to R2 before counting their transitions.
      const job = /^\.cache\/ingestion-jobs\/[a-f0-9-]{36}\.json$/.test(key) && length <= 256*1024
        ? await request.arrayBuffer() : null;
      await this.env.STATE.put(STATE_PREFIX + key, job ?? request.body);
      if (job) this.ctx.waitUntil(savedJobMetric(new Response(job)));
      return new Response(null, { status: 204 });
    }
    return new Response(null, { status: 405 });
  }
}

// A single credential owner coordinates this bounded beta collector and renderer.
// All requests resolve to this fixed ID; visitors cannot start additional VMs.
export class BagloreBackend extends DurableObject<Env> {
  private starting: Promise<void> | undefined;

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env);
    if (ctx.container?.running) ctx.waitUntil(ctx.container.setInactivityTimeout(IDLE_MS));
  }

  private async ready(origin: string, versionId: string): Promise<void> {
    const container = this.ctx.container!;
    const image = await reconcileContainerImage(container, PORT, versionId);
    if (image.replaced) console.info(JSON.stringify({event:'container-image-updated'}));
    if (!container.running) {
      await container.interceptOutboundHttp('baglore.storage', this.ctx.exports.StateGateway);
      container.start({ image: container.images.base, instance: {vcpu:4,memoryMib:6144,diskMb:12000}, enableInternet: true,
        labels: containerReleaseLabels(image),
        env: containerEnv(this.env, origin, versionId) });
      this.ctx.waitUntil(container.monitor().catch(() => {
        console.error(JSON.stringify({ event: 'container-exited' }));
      }));
    }
    await container.setInactivityTimeout(IDLE_MS);
    const port = container.getTcpPort(PORT);
    for (let attempt = 0; attempt < 180; attempt++) {
      try {
        const response = await port.fetch('http://container/health', { signal: AbortSignal.timeout(1000) });
        await response.body?.cancel();
        if (response.ok) return;
      } catch { /* A running container may still be restoring state. */ }
      await scheduler.wait(250);
    }
    throw new Error('Backend is still starting');
  }

  async fetch(request: Request): Promise<Response> {
    const source = new URL(request.url);
    this.starting ??= this.ready(source.origin,request.headers.get('X-Trenchbook-Release')||'').finally(() => { this.starting = undefined; });
    await this.starting;
    if (source.pathname === '/__ops/access' && request.method === 'POST') {
      if (request.headers.get('Origin') !== source.origin) return json({ error: 'Use the same origin' }, 403);
      const process = await this.ctx.container!.exec(['python3', '-m', 'baglore.cloud', '--check-access'], {
        cwd: '/app', env: containerEnv(this.env, source.origin),
      });
      const output = await process.output();
      if (output.exitCode !== 0) return json({ error: 'Access diagnostics could not run' }, 503);
      return json(JSON.parse(new TextDecoder().decode(output.stdout)));
    }
    if (source.pathname === '/__ops/recover' && request.method === 'POST') {
      if (request.headers.get('Origin') !== source.origin) return json({error:'Use the same origin'},403);
      let command: string[];
      try { command = recoveryCommand(await request.json()); }
      catch { return json({error:'Use an exact saved job, source snapshot, and apply flag'},400); }
      const process = await this.ctx.container!.exec(command, {cwd:'/app',user:'node:node',
        env:{BAGLORE_DURABLE_STORAGE:'1'},signal:AbortSignal.timeout(90_000)});
      const output = await process.output();
      if (output.exitCode !== 0) return json({error:'Saved-data recovery failed',exitCode:output.exitCode,
        detail:new TextDecoder().decode(output.stderr).trim().slice(0,1000)},500);
      return json(JSON.parse(new TextDecoder().decode(output.stdout)));
    }
    if (source.pathname === '/__ops/restart' && request.method === 'POST') {
      if (request.headers.get('Origin') !== source.origin) return json({ error: 'Use the same origin' }, 403);
      const health = await this.ctx.container!.getTcpPort(PORT).fetch('http://container/health');
      const status = await health.json<{ activeJobs: boolean }>();
      if (status.activeJobs) return json({ error: 'Wait for active jobs before restarting' }, 409);
      await this.ctx.container!.destroy();
      return json({ status: 'stopped' });
    }
    if (request.method === 'POST') {
      // Durable alarms keep active work alive even after the visitor closes a tab.
      await this.ctx.storage.setAlarm(Date.now() + 30_000);
    }
    const headers = new Headers(request.headers);
    headers.delete('Authorization');
    headers.delete('Cookie');
    headers.delete('Host');
    headers.set('X-Baglore-Host', source.host);
    source.protocol = 'http:';
    source.host = 'container';
    return this.ctx.container!.getTcpPort(PORT).fetch(new Request(source, { method: request.method,
      headers, body: request.body, redirect: 'manual' }));
  }

  async alarm(): Promise<void> {
    if (!this.ctx.container?.running) return;
    try {
      const response = await this.ctx.container.getTcpPort(PORT).fetch('http://container/health');
      const health = await response.json<{ activeJobs: boolean }>();
      if (health.activeJobs) {
        await this.ctx.container.setInactivityTimeout(IDLE_MS);
        await this.ctx.storage.setAlarm(Date.now() + 30_000);
      }
    } catch {
      if (this.ctx.container.running) await this.ctx.storage.setAlarm(Date.now() + 30_000);
    }
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const clerk = usesClerk(env);
    if (!clerk) return json({error:'Authentication is not configured'},503);
    if (url.pathname === '/_visit') return browserMetric(request,false);
    if (url.pathname === '/api/auth/config') {
      try { return json({...publicAuthConfig(env),release:env.CF_VERSION_METADATA?.id||null}); }
      catch { return json({error:'Authentication is not configured'},503); }
    }
    if (url.pathname === '/api/yearbook') {
      if (request.method !== 'GET') return json({error:'Method not allowed'},405);
      try { return json({members:await yearbook(env)}); }
      catch { return json({error:'The class could not load. Please retry.'},503); }
    }
    let principal: {userId:string;sessionId?:string;isAdmin:boolean}|null = null;
    if (isPrivateRoute(url.pathname)) {
      if (!env.CLERK_SECRET_KEY || !env.CLERK_PUBLISHABLE_KEY) return json({error:'Authentication is not configured'},503);
      try { principal = await clerkPrincipal(request,env); }
      catch { return json({error:'Please sign in again'},401); }
      if (!principal) return json({error:'Sign in with X to continue'},401);
    }
    if (url.pathname === '/api/me/event') return browserMetric(request,!!principal);
    if (url.pathname === '/api/auth/session') return json({authenticated:true,...principal});
    if (requiresAdmin(url.pathname,request.method) && !principal?.isAdmin) return json({error:'Administrator access required'},403);
    if (!['GET','HEAD','POST'].includes(request.method)) return json({error:'Method not allowed'},405);
    try {
      const asset = publicAsset(url.pathname, request.method);
      const trusted = backendRequest(request,principal,env.USER_GENERATION_ENABLED==='1',env.CF_VERSION_METADATA?.id||'');
      const local = localBackend(trusted,env);
      let forwarded = trusted;
      if (['/sign-in','/sign-up','/sso-callback'].includes(url.pathname)) {
        url.pathname='/';forwarded=new Request(url,trusted);
      }
      const response = asset ??
        (local ? await fetch(local) : await env.BACKEND.getByName('credential-owner-v1').fetch(forwarded));
      const protectedResponse = new Response(response.body,response);
      protectedResponse.headers.set('X-Content-Type-Options','nosniff');
      protectedResponse.headers.set('Content-Security-Policy',authCsp(env));
      protectedResponse.headers.set('Referrer-Policy','strict-origin-when-cross-origin');
      if(env.CF_VERSION_METADATA?.id)protectedResponse.headers.set('X-Trenchbook-Worker-Version',env.CF_VERSION_METADATA.id);
      return protectedResponse;
    } catch (error) {
      const message=error instanceof Error?error.message:'';
      const safeReason=['Backend image is not configured','Cannot safely check the previous backend before upgrading','Backend is still starting'].includes(message)
        || /^Cannot read properties of (?:undefined|null) \(reading 'id'\)$/.test(message)
        || /^Label (?:names|values) cannot exceed \d+ bytes \(index \d+\)$/.test(message)
        ? message : 'Backend startup or forwarding failed';
      console.error(JSON.stringify({ event: 'backend-unavailable', errorType:error instanceof Error?error.name:'Unknown',
        reason:safeReason }));
      return json({ error: 'Baglore is starting. Please retry shortly.' }, 503);
    }
  },
} satisfies ExportedHandler<Env>;
