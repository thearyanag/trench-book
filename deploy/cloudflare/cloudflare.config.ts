import { bindings, defineConfig, defineContainer, exports } from 'cf/config';
import * as entrypoint from './src/index.ts' with { type: 'cf-worker' };

const backend = defineContainer({
  name: 'baglore-backend',
  schedulingPolicy: 'durable-object',
  images: { base: { dockerfile: '../../Dockerfile', buildContext: '../..' } },
  observability: { enabled: true },
});

export default defineConfig(({mode}) => {
const localAuth = mode === 'auth-development';
const workerName = localAuth ? 'trenchbook-auth-dev' : 'baglore';
return {
  worker: {
    name: workerName,
    entrypoint,
    compatibilityDate: '2026-12-07',
    workersDev: false,
    previewUrls: false,
    domains: localAuth ? [] : ['trenchbook.fun'],
    env: {
      STATE: bindings.r2({ name: 'baglore-state' }),
      AUTH_PROVIDER: bindings.text('clerk'),
      CF_VERSION_METADATA: bindings.versionMetadata(),
      // Verified readers can create their own bounded, account-scoped editions.
      USER_GENERATION_ENABLED: bindings.text('1'),
      // Public keys belong to separate development and production instances.
      CLERK_PUBLISHABLE_KEY: bindings.text(localAuth ? 'pk_test_YW1wbGUtY2hvdy03NDU0LmNsZXJrLmFjY291bnRzLmRldiQ' : 'pk_live_Y2xlcmsudHJlbmNoYm9vay5mdW4k'),
      CLERK_SECRET_KEY: bindings.secret(),
      CLERK_AUTHORIZED_PARTIES: bindings.text(localAuth ? 'http://localhost:8787' : 'https://trenchbook.fun'),
      CLERK_ADMIN_USER_IDS: bindings.text(''),
      LOCAL_BACKEND_ORIGIN: bindings.text(localAuth ? 'http://127.0.0.1:8766' : ''),
      COINGECKO_API_KEY: localAuth ? bindings.text('') : bindings.secret(),
      PERPLEXITY_API_KEY: localAuth ? bindings.text('') : bindings.secret(),
      PUMP_COOKIE: localAuth ? bindings.text('') : bindings.secret(),
      PUMP_USER_AGENT: localAuth ? bindings.text('') : bindings.secret(),
      FOMO_COOKIE: localAuth ? bindings.text('') : bindings.secret(),
      FOMO_USER_AGENT: localAuth ? bindings.text('') : bindings.secret(),
      BACKEND: bindings.durableObject({ worker: workerName, exportName: 'BagloreBackend' }),
    },
    exports: { BagloreBackend: exports.durableObject({ storage: 'sqlite', container: localAuth ? undefined : backend }) },
    observability: {
      enabled: true,
      headSamplingRate: 0.1,
      redactQueryString: true,
      // Retain structured events even for a low-traffic launch. Keep raw
      // request URLs out of invocation logs and keep traces sampled separately.
      logs: {enabled: true, headSamplingRate: 1, invocationLogs: false, persist: true},
      traces: { enabled: true, headSamplingRate: 0.05 },
    },
  },
  containers: localAuth ? [] : [backend],
};
});
