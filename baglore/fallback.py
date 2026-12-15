"""Small, deterministic decks from supported facts after whole-deck rejection."""
from collections import Counter
from copy import deepcopy
from datetime import datetime
from decimal import Decimal, InvalidOperation
import math
import re
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo
from .identity import solana_address
from .history_cards import DAY, KINDS as HISTORY_KINDS

FALLBACK_POLICY = 'supported-facts-v1'
MAX_FALLBACK_CARDS = 8
HEADLINES = {
    'before-graduation': ['BEFORE', 'GRADUATION.'],
    'early-still-here': ['EARLY IN.', 'STILL OPEN.'],
    'packed-house': ['A BUSY', 'MINUTE.'],
    'where-did-they-go': ['A QUIETER', 'ROOM.'],
    'collection': ['YOUR TOKEN', 'LINEUP.'],
    'fomo-audience': ['YOUR FOMO', 'PROFILE.', 'ON RECORD.'],
    'fomo-thesis': ['YOUR WORDS.', 'ON RECORD.'],
    'thesis': ['YOUR WORDS.', 'ON RECORD.'],
    'best-call': ['YOUR PUBLIC', 'CALL.', 'ON RECORD.'],
    'conviction': ['YOUR', 'LONGEST', 'HOLD.'],
    'soulmate': ['ONE CASHTAG.', 'SO MANY', 'CHAPTERS.'],
    'fomo-seasons': ['YOUR YEAR.', 'IN CHAPTERS.'],
    'hours': ['YOUR', 'TRADING', 'HOURS.'],
}
RECEIPT_HOSTS = {'fomo.family', 'pump.fun', 'solscan.io', 'solana.fm',
                 'frontend-api-v3.pump.fun', 'www.geckoterminal.com'}


def number(value):
    if isinstance(value, bool) or value is None:
        raise ValueError('Missing numeric fact')
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError('Non-finite fact')
    return result


def timestamp(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(value): raise ValueError('Invalid timestamp')
        return float(value)
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None: raise ValueError('A dated fact needs a timezone')
    return result.timestamp()


def count(value):
    return type(value) is int and value >= 0


def token(value):
    if not (isinstance(value, dict) and isinstance(value.get('asset'), str)
            and re.fullmatch(r'[a-z0-9_-]+:[A-Za-z0-9]+', value['asset'])
            and isinstance(value.get('label'), str) and value['label'].startswith('$')): return False
    network, address = value['asset'].split(':', 1)
    return solana_address(address) if network == 'solana' else bool(re.fullmatch(r'0x[0-9a-fA-F]{40}', address))


def receipts(card):
    rows = card.get('receipts')
    if not isinstance(rows, list) or not rows: return False
    for row in rows:
        url = urlsplit(row['url'])
        if url.scheme != 'https' or url.hostname not in RECEIPT_HOSTS or url.username or url.password:
            return False
    return True


def position(row, begin, end):
    if not row.get('id') or not token(row.get('token')): return False
    source = urlsplit(row['url'])
    if source.scheme != 'https' or source.hostname != 'fomo.family' or parse_qs(source.query).get('tradeId') != [row['id']]: return False
    opened, closed = timestamp(row['openedAt']), timestamp(row['closedAt'])
    if not opened <= closed or not begin <= closed <= end: return False
    basis, pnl = number(row['basis']), number(row['reportedPnl'])
    if basis <= 0 or number(row['entryPrice']) <= 0 or number(row['exitPrice']) <= 0: return False
    return abs(number(row['returnRatio']) - pnl / basis) <= Decimal('0.00001')


def headline(card):
    if card['kind'] == 'fomo-position':
        return (['A TOUGHER', 'CHAPTER.'] if number(card['values']['reportedPnl']) < 0
                else ['A POSITION', 'WORTH', 'REMEMBERING.'])
    if card['kind'] == 'fomo-top-five':
        return ['THE TOUGHER', 'CHAPTERS.'] if card.get('outcome') == 'loss' else ['YOUR WINNING', 'CHAPTERS.']
    return HEADLINES[card['kind']]


def history_supported(card, begin, end):
    kind, v = card['kind'], card['values']
    if v['source'] not in ('Fomo','Wallet') or card['platform'] != v['source']:
        return False
    if kind == 'collection':
        return (all(count(v[key]) for key in ('distinct','once','repeat','entries'))
                and v['distinct'] == v['once'] + v['repeat'] >= 3
                and v['entries'] >= v['once'] + 2*v['repeat'])
    at = timestamp(v['entryAt'])
    if (not token(card.get('token')) or card['token']['asset'] != v['asset']
            or not solana_address(v['pool']) or not begin <= at < end
            or timestamp(card['receipts'][0]['at']) != at or len(card['receipts']) < 2
            or card['receipts'][1]['url'] != 'https://www.geckoterminal.com/solana/pools/'+v['pool']):
        return False
    if kind in ('before-graduation','early-still-here'):
        grad = timestamp(v['graduatedAt'])
        if not begin <= grad < end or at-grad != v['offsetSeconds']:
            return False
        if v['source']=='Fomo' and abs(at-grad)<60:
            return False
        if kind == 'before-graduation':
            return at < grad
        snapshot = timestamp(v['openAt'])
        return (abs(at-grad)<=3600 and grad<=snapshot<=end
                and count(v['daysOpen']) and (snapshot-at)//DAY == v['daysOpen'] >= 7)
    def window(row, stop, duration):
        return (begin <= timestamp(row['from']) == stop-duration and timestamp(row['toExclusive']) == stop <= end
                and count(row['trades']) and count(row['wallets']) and row['trades'] >= row['wallets'] > 0)
    if v['before']['wallets'] < 50:
        return False
    if kind == 'packed-house':
        return window(v['before'],at,60)
    return (window(v['before'],at,300) and window(v['after'],at+30*DAY,300)
            and 2*v['after']['wallets'] <= v['before']['wallets'])


def supported(card, model):
    """Check known fact shapes and arithmetic; narrative/price-counterfactual cards are excluded."""
    try:
        kind, v = card['kind'], card['values']
        begin, end = timestamp(model['period']['from']), timestamp(model['period']['to'])
        if not 0 < end - begin <= 370 * 86400: return False
        if kind == 'hours':
            times = model['activityTimes']; zone = ZoneInfo(model['period']['timezone'])
            if not times or v['timezone'] != model['period']['timezone']: return False
            if not all(begin <= timestamp(t) <= end for t in times): return False
            actual = Counter(str(datetime.fromtimestamp(timestamp(t), zone).hour) for t in times)
            return (v['transaction_count'] == len(times) and count(v['transaction_count'])
                    and all(count(n) and 0 <= int(h) < 24 for h, n in v['hourly_swap_transactions'].items())
                    and {h:n for h,n in v['hourly_swap_transactions'].items() if n} == dict(actual))
        if not receipts(card): return False
        if kind in HISTORY_KINDS:
            return history_supported(card, begin, end)
        if kind == 'fomo-audience':
            return (count(v['followers']) and count(v['following']) and timestamp(v['observedAt']) > 0
                    and (v.get('rank') is None or count(v['rank']) and v['rank'] > 0))
        if kind == 'fomo-position': return position(v, begin, end)
        if kind == 'fomo-top-five':
            rows = card['positions']; loss = card.get('outcome') == 'loss'
            return (0 < len(rows) <= 5 and len({p['id'] for p in rows}) == len(rows)
                    and all(position(p, begin, end) and (number(p['reportedPnl']) < 0 if loss else number(p['reportedPnl']) > 0) for p in rows))
        if kind in ('fomo-thesis', 'thesis'):
            linked = card['storyPosition']
            return (bool(v['quote'].strip()) and begin <= timestamp(v['at']) <= end
                    and token(card.get('token')) and card['token']['asset'] == linked['token']['asset']
                    and position(linked, begin, end) and number(v['reportedPnl']) == number(linked['reportedPnl']))
        if kind == 'best-call':
            called, peak = timestamp(v['at']), timestamp(v['peakAt'])
            return (token(card.get('token')) and count(v['calls']) and v['calls'] > 0
                    and begin <= called <= peak <= end and number(v['price']) > 0
                    and number(v['peakPrice']) > 0 and number(v['peak']) >= 1
                    and abs(number(v['peakPrice']) / number(v['price']) - number(v['peak'])) <= Decimal('0.00001'))
        if kind == 'soulmate':
            return (token(card.get('token')) and card['token']['asset'] == v['asset']
                    and count(v['swap_transactions']) and v['swap_transactions'] >= 2
                    and count(v['active_days']) and 0 < v['active_days'] <= v['swap_transactions'])
        if kind == 'conviction':
            opened = timestamp(v['episode_opened_at']); duration = number(v['holding_seconds_in_period'])
            return (token(card.get('token')) and card['token']['asset'] == v['asset']
                    and type(v['still_open']) is bool and opened <= end
                    and 0 < duration <= Decimal(str(end - max(begin, opened) + 60)))
        if kind == 'fomo-seasons':
            months = v['months']; by_month = {m['month']:m['positions'] for m in months}
            zone = ZoneInfo(model['period']['timezone'])
            first = datetime.fromtimestamp(begin, zone).strftime('%Y-%m')
            last = datetime.fromtimestamp(end, zone).strftime('%Y-%m')
            return (bool(months) and len(months) == len(by_month)
                    and all(re.fullmatch(r'\d{4}-(?:0[1-9]|1[0-2])', key) and first <= key <= last and count(n) for key,n in by_month.items())
                    and count(v['positions']) and v['positions'] > 0 and sum(by_month.values()) == v['positions']
                    and by_month[v['busiest']['month']] == v['busiest']['positions'] == max(by_month.values()))
    except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError):
        return False
    return False


def build(model, decisions, threshold):
    from .editorial import EditorialError, align_recap, fact_ids, position_facts
    records = {row['id']:row for row in decisions}
    eligible = [deepcopy(c) for c in model['cards'] if c['id'] in records
                and number(records[c['id']]['fit']) >= Decimal(str(threshold)) and supported(c, model)]
    selected = []; used = set(); kinds = set()
    def add(card):
        if len(selected) >= MAX_FALLBACK_CARDS - 2: return
        ids = fact_ids(card)
        outcome = (number(card['values']['reportedPnl']) < 0) if card['kind'] == 'fomo-position' else card.get('outcome')
        key = (card['kind'], outcome if card['kind'] in ('fomo-position', 'fomo-top-five') else None)
        if ids & used or key in kinds: return
        card['editorialHeadline'] = headline(card); card['factualCopy'] = True
        selected.append(card); used.update(ids); kinds.add(key)
    def pick(kind, metric=lambda c: 0):
        pool = [c for c in eligible if c['kind'] == kind]
        if pool: add(max(pool, key=lambda c:(metric(c), c['id'])))
    for kind in ('fomo-audience', 'best-call', 'fomo-thesis', 'thesis'): pick(kind)
    for loss in (False, True):
        if any((number(p['reportedPnl']) < 0) == loss for c in selected for p in position_facts(c)): continue
        ranked = [c for c in eligible if c['kind'] == 'fomo-top-five' and (c.get('outcome') == 'loss') == loss]
        singles = [c for c in eligible if c['kind'] == 'fomo-position' and (number(c['values']['reportedPnl']) < 0) == loss]
        pool = (ranked or singles) if loss else (singles or ranked)
        if pool: add(max(pool, key=lambda c:(max(abs(number(p['reportedPnl'])) for p in position_facts(c)), c['id'])))
    pick('conviction', lambda c:number(c['values']['holding_seconds_in_period']))
    pick('soulmate', lambda c:c['values']['swap_transactions'])
    pick('fomo-seasons'); pick('hours')
    for card in sorted((c for c in eligible if c['kind'] in HISTORY_KINDS),
                       key=lambda c: records[c['id']]['fit'], reverse=True):
        add(card)
    if not selected:
        raise EditorialError('insufficient-supported-cards', 'There are not enough supported moments for a fallback story. Add another source or try a different period.')
    result = deepcopy(model); by_id = {c['id']:c for c in result['cards']}
    result['cards'] = [by_id['cover'], *selected, by_id['summary']]
    result['defaultSelection'] = [c['id'] for c in result['cards']]
    result['specialEditionsUnlocked'] = []
    align_recap(result, selected)
    # Source-labelled signed outcomes take priority over activity counts in this recap.
    if result.get('sourceType') == 'personal':
        stories = []
        for loss in (False, True):
            rows = [(c,p) for c in selected for p in position_facts(c) if (number(p['reportedPnl']) < 0) == loss]
            if rows:
                card,p = max(rows,key=lambda row:abs(number(row[1]['reportedPnl'])))
                stories.append({'cardId':card['id'],'label':'A tougher chapter' if loss else 'Fomo highlight',
                                'type':'money','value':p['reportedPnl'],'token':p['token'],'source':'Fomo · reported result'})
        summary = result['cards'][-1]
        if stories:
            summary['values']['stories'] = stories
            summary['tokens'] = [s['token'] for s in stories]
    checks = [{'id':c['id'],'kind':c['kind'],'support':float(records[c['id']]['fit'])} for c in selected]
    return result, checks


def valid_completed(model, threshold):
    """A fallback tag alone is never sufficient to publish a candidate model."""
    try:
        meta = model['editorial']; cards = model['cards']; ids = model['defaultSelection']
        checks = meta['fallbackChecks']
        if meta.get('fallbackPolicy') != FALLBACK_POLICY or meta.get('selectedDeck') != 'supported_fallback': return False
        if not 3 <= len(ids) <= MAX_FALLBACK_CARDS or [c['id'] for c in cards] != ids: return False
        if ids[0] != 'cover' or ids[-1] != 'summary' or len(set(ids)) != len(ids): return False
        if [row['id'] for row in checks] != ids[1:-1]: return False
        used = set()
        from .editorial import fact_ids
        for card, row in zip(cards[1:-1], checks):
            if number(row['support']) < Decimal(str(threshold)) or row['kind'] != card['kind']: return False
            if not card.get('factualCopy') or card.get('editorialHeadline') != headline(card) or not supported(card, model): return False
            facts = fact_ids(card)
            if facts & used: return False
            used.update(facts)
        return cards[-1]['values'].get('recapAligned') is True and cards[-1]['values'].get('selectedStoryIds') == ids[1:-1]
    except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError):
        return False
