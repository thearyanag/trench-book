import { bindings, defineConfig, defineContainer, exports } from 'cf/config';
import * as entrypoint from './src/index.ts' with { type: 'cf-worker' };

const backend = defineContainer({
  name: 'baglore-backend',
  schedulingPolicy: 'durable-object',
  images: { base: { dockerfile: '../../Dockerfile', buildContext: '../..' } },
  observability: { enabled: true },
});

export default defineConfig({
  worker: {
    name: 'baglore',
    entrypoint,
    compatibilityDate: '2026-12-07',
    workersDev: true,
    previewUrls: false,
    env: {
      STATE: bindings.r2({ name: 'baglore-state' }),
      PREVIEW_PASSWORD: bindings.secret(),
      COINGECKO_API_KEY: bindings.secret(),
      PERPLEXITY_API_KEY: bindings.secret(),
      PUMP_COOKIE: bindings.secret(),
      PUMP_USER_AGENT: bindings.secret(),
      FOMO_COOKIE: bindings.secret(),
      FOMO_USER_AGENT: bindings.secret(),
      BACKEND: bindings.durableObject({ worker: 'baglore', exportName: 'BagloreBackend' }),
    },
    exports: { BagloreBackend: exports.durableObject({ storage: 'sqlite', container: backend }) },
    observability: {
      enabled: true,
      headSamplingRate: 0.1,
      redactQueryString: true,
      traces: { enabled: true, headSamplingRate: 0.05 },
    },
  },
  containers: [backend],
});
