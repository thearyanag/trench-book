import {editionPersonality} from './edition-title.js';

const count = n => Number.isSafeInteger(n) && n > 0 ? n.toLocaleString('en-US') : '';
// Never interpolate quotes, handles, wallet addresses or free-form ticker text
// into an external URL. Only simple cashtags can appear in a draft.
function ticker(card) {
  const tag = card?.token?.label;
  return typeof tag === 'string' && /^\$(?=[A-Za-z0-9_]*[A-Za-z])[A-Za-z0-9_]{1,15}$/.test(tag) ? tag : '';
}

export function recapCaption(cards, stats = {}) {
  const {title, card} = editionPersonality(cards, stats);
  const intro = title === 'On Record' ? 'my year in the trenches.' : 'apparently i’m ' + title + '.';
  const facts = [];
  const tag = ticker(card);
  if (tag && (title === 'The Lifer' || title === 'The Believer')) {
    const days = Math.floor(card.values.holding_seconds_in_period / 86400);
    if (days <= 366) facts.push('held ' + tag + ' for ' + days + ' days.');
  } else if (tag && title === 'The Loyalist') {
    facts.push('traded ' + tag + ' on ' + count(card.values.active_days) + ' different days.');
  } else if (tag && title === 'The Regular') {
    facts.push('kept coming back to ' + tag + '.');
  }
  const call = cards.find(c => c.kind === 'best-call');
  const peak = call?.values?.peak;
  if (ticker(call) && Number.isFinite(peak) && peak >= 2 && peak < 1e9) {
    facts.push(ticker(call) + ' hit ' + peak.toFixed(2) + '× after my call.');
  }
  if (!facts.length) {
    if (count(stats.positions) && count(stats.tokens)) {
      facts.push(count(stats.positions) + ' positions. ' + count(stats.tokens) + ' tokens.');
    } else if (count(stats.swaps) && count(stats.activeDays)) {
      facts.push(count(stats.swaps) + ' trades. ' + count(stats.activeDays) + ' active days.');
    }
  }
  return [intro, facts.join(' '), 'class of ’26. what’s yours?\nhttps://trenchbook.fun'].filter(Boolean).join('\n\n');
}

export function xIntent(caption) {
  const url = new URL('https://x.com/intent/tweet');
  url.searchParams.set('text',caption);
  return url.href;
}

// Called directly in the button's click handler. Safari requires the write
// to begin in the user gesture, before any async work or change of focus.
export async function copyRecap(file) {
  try {
    if (!file?.size || file.type !== 'image/png' || !navigator.clipboard?.write ||
        typeof ClipboardItem === 'undefined') return false;
    await navigator.clipboard.write([new ClipboardItem({'image/png':file})]);
    return true;
  } catch {
    return false;
  }
}
