import { DurableObject, WorkerEntrypoint } from 'cloudflare:workers';
import { allowedFile, authenticated, MAX_FILE, STATE_PREFIX } from './policy.mjs';

const PORT = 8080;
const IDLE_MS = 2 * 60_000;
function containerEnv(env: Env, origin: string): Record<string, string> {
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
      await this.env.STATE.put(STATE_PREFIX + key, request.body);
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

  private async ready(origin: string): Promise<void> {
    const container = this.ctx.container!;
    if (!container.running) {
      await container.interceptOutboundHttp('baglore.storage', this.ctx.exports.StateGateway);
      container.start({ image: container.images.base, instance: 'standard-2', enableInternet: true,
        env: containerEnv(this.env, origin) });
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
    this.starting ??= this.ready(source.origin).finally(() => { this.starting = undefined; });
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
    if (!env.PREVIEW_PASSWORD) return json({ error: 'Preview access is not configured' }, 503);
    if (!await authenticated(request.headers.get('Authorization'), env.PREVIEW_PASSWORD)) {
      return new Response('Baglore preview', { status: 401,
        headers: { 'WWW-Authenticate': 'Basic realm="Baglore preview", charset="UTF-8"', 'Cache-Control': 'no-store' } });
    }
    try {
      return await env.BACKEND.getByName('credential-owner-v1').fetch(request);
    } catch {
      console.error(JSON.stringify({ event: 'backend-unavailable' }));
      return json({ error: 'Baglore is starting. Please retry shortly.' }, 503);
    }
  },
} satisfies ExportedHandler<Env>;
