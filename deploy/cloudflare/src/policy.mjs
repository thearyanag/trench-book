export const STATE_PREFIX = 'state/v1/';
export const MAX_FILE = 64 * 1024 * 1024;

export function allowedFile(key) {
  if (typeof key !== 'string' || !key || key.includes('\\') || key.includes('\0')) return false;
  const parts = key.split('/');
  if (parts.some(p => !p || p === '.' || p === '..')) return false;
  if (['.cache/credentials/fomo-session.json', '.cache/credentials/pump-request-headers.json'].includes(key)) return true;
  const prefixes = ['.cache/wraps/', '.cache/library/', '.cache/generated-sources/', '.cache/editorial/', '.cache/ingestion-jobs/',
    '.cache/pump/', '.cache/fomo/', '.cache/coingecko/', '.cache/pump-profiles/', 'outputs/social/'];
  if (prefixes.some(p => key.startsWith(p)) && key.endsWith('.json')) return true;
  if (['web/assets/tokens/', 'web/assets/profiles/'].some(p => key.startsWith(p))) {
    return /\.(json|png|jpg|webp|gif)$/i.test(key);
  }
  return parts.length === 4 && parts[0] === '.cache' && parts[1] === 'video-exports'
    && ['status.json', 'film.mp4', 'poster.jpg'].includes(parts[3]);
}

export async function authenticated(header, password) {
  if (!password || typeof header !== 'string' || header.length > 512) return false;
  const expected = 'Basic ' + btoa('baglore:' + password);
  const encode = value => new TextEncoder().encode(value);
  const [a, b] = await Promise.all([header, expected].map(s => crypto.subtle.digest('SHA-256', encode(s))));
  // Hashes have fixed lengths; the comparison never short-circuits on a byte.
  let difference = 0;
  const left = new Uint8Array(a), right = new Uint8Array(b);
  for (let i = 0; i < left.length; i++) difference |= left[i] ^ right[i];
  return difference === 0;
}
