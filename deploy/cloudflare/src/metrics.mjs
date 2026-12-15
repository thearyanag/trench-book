// Keep these low-cardinality fields in sync with the saved Trenchbook queries in
// Workers Observability. Never log the input request, job or authenticated user.
const sources = new Set(['direct_or_unknown','internal','x','search','telegram','discord','other']);
const actions = new Set(['recap_view','share_click','video_download']);
const outcomes = new Map([
  ['queued','wrap_started'], ['complete','wrap_created'], ['failed','wrap_failed'],
  ['insufficient-data','wrap_insufficient_data'], ['authentication-required','wrap_failed'],
  ['rate-limited','wrap_failed'], ['interrupted','wrap_interrupted']
]);

function record(event, dimensions = {}) {
  try {
    console.info({message:'Trenchbook activity',tbAnalytics:'v1',tbEvent:event,...dimensions});
  } catch { /* Telemetry must never affect serving or saving a wrap. */ }
}

export function browserMetric(request, signedIn) {
  const {pathname, origin, search} = new URL(request.url);
  const headers = request.headers;
  if (request.method !== 'POST' || headers.get('Origin') !== origin || search ||
      (request.body !== null && headers.get('content-length') !== '0'))
    return new Response(null,{status:400});
  const event = headers.get('X-Trenchbook-Event');
  if (pathname === '/_visit' && event === 'page_view') {
    const source = headers.get('X-Trenchbook-Source');
    const screen = headers.get('X-Trenchbook-Screen');
    if (!sources.has(source) || !['narrow','wide'].includes(screen)) return new Response(null,{status:400});
    record(event,{tbSource:source,tbScreen:screen});
  } else if (pathname === '/api/me/event' && signedIn && actions.has(event)) {
    record(event);
  } else return new Response(null,{status:400});
  return new Response(null,{status:204,headers:{'Cache-Control':'no-store'}});
}

// Count durable state transitions, even when the user closes the browser.
// Running progress updates and reads of a previously saved wrap are ignored.
export async function savedJobMetric(copy) {
  try {
    const job = await copy.json();
    if (!job?.owner || job.platform !== 'combined') return;
    const event = outcomes.get(job.status);
    if (event) record(event);
  } catch { /* Best effort. Never include job contents in diagnostics. */ }
}
