"""Historical Solana moments. Fomo openings and wallet buys are separate evidence."""
from collections import defaultdict
from dataclasses import dataclass
from urllib.parse import quote

from .common import DEFAULT_QUOTES, iso, stamp
from .concurrency import ordered_map
from .fomo_wrap import number, token as fomo_token
from .identity import solana_address
from .ingest import FetchError
from .viewmodels import period_swaps, token_info

DAY = 86400
KINDS = ('before-graduation', 'early-still-here', 'packed-house', 'where-did-they-go', 'collection')
TITLES = dict(zip(KINDS, ('Before graduation', 'Early and still here', 'Packed house',
                          'Where did they go?', 'The collection')))
# A bounded historical sample per wrap. The shared client also enforces its total budget.
MAX_MINTS, MAX_POOLS, PAGES = 720, 4, 4


@dataclass
class Entry:
    source: str
    token: dict
    at: int
    receipt: str
    pool: str = ''
    open_at: int = 0
    clean: bool = True
    position_id: str = ''

    @property
    def mint(self):
        return self.token['asset'].split(':', 1)[1]


def _wallet(report, dataset):
    if not report or not dataset.get('coverage', {}).get('trades_complete'):
        return
    closing = dataset.get('closing') or {}
    end = stamp(report['period']['to'])
    open_positions = set()
    if closing.get('complete') and closing.get('at') and stamp(closing['at']) == end:
        for e in report['ledger']['episodes']:
            balance = closing.get('balances', {}).get(e['asset'], {})
            if (e['balance_exact'] and e['closed_at'] is None and not e['opening_inherited']
                    and e['buys'] and e['buys'][0]['time'] == e['opened_at']
                    and (number(balance.get('quantity')) or 0) > 0):
                open_positions.add((e['asset'], e['opened_at']))
    for e in period_swaps(report):
        if e.get('network') != 'solana' or not e.get('tx'):
            continue
        for key, delta in e['deltas'].items():
            if (key not in report['metrics']['token_activity'] or key in DEFAULT_QUOTES
                    or not key.startswith('solana:') or not solana_address(key[7:])
                    or (number(delta) or 0) <= 0):
                continue
            pools = e.get('asset_pools', {}).get(key, [])
            yield Entry('Wallet', token_info(key, dataset['metadata']), e['time'],
                        'https://solscan.io/tx/' + e['tx'], pools[0] if len(pools) == 1 else '',
                        end if (key, e['time']) in open_positions else 0)


def _fomo(source, start, end):
    if not source:
        return
    profile = source['profile']
    snapshot = stamp(source['snapshotAt'])
    seen = set()
    for active, rows in [(False, source['closedPositions']), (True, source.get('activePositions', []))]:
        for row in rows:
            trade = row['trade']
            identity = trade.get('id')
            if (not identity or identity in seen or row.get('userId', profile['id']) != profile['id']
                    or trade.get('networkId') != 1399811149 or not solana_address(trade.get('tokenAddress'))
                    or not trade.get('createdAt') or (number(trade.get('sumSwapOpen')) or 0) <= 0):
                continue
            seen.add(identity)
            at = stamp(trade['createdAt'])
            if not start <= at < min(snapshot, end) or active == bool(trade.get('closedAt')):
                continue
            clean = (not trade.get('isExternallyReceived') and number(trade.get('sumTransferIn')) == 0
                     and number(trade.get('sumTransferOut')) == 0)
            # A current position list cannot establish an open position at a past cutoff.
            opened = (active and snapshot <= end and clean and number(trade.get('sumSwapClosed')) == 0
                      and (number(trade.get('humanTokenAmount')) or 0) > 0)
            yield Entry('Fomo', fomo_token(trade), at,
                        'https://fomo.family/profile/' + profile['userHandle'] + '?tradeId=' + quote(str(identity)),
                        open_at=snapshot if opened else 0, clean=clean, position_id=str(identity))


def _card(kind, entry, facts, note, pool=None):
    link = {'label':entry.source + (' position' if entry.source == 'Fomo' else ' purchase'),
            'url':entry.receipt, 'at':iso(entry.at)}
    result = {'id':kind, 'kind':kind, 'theme':'plum', 'title':TITLES[kind], 'description':note,
              'platform':entry.source, 'sourceLabel':entry.source + ' · Solana', 'sourceNote':note,
              'values':{'source':entry.source, **facts}, 'receipts':[link]}
    if kind != 'collection':
        result['token'] = entry.token
        result['values'].update(entryAt=iso(entry.at), asset=entry.token['asset'], pool=pool)
        if entry.position_id:
            result['values']['positionId'] = entry.position_id
        result['receipts'].append({'label':'CoinGecko · Solana pool',
                                   'url':'https://www.geckoterminal.com/solana/pools/' + pool})
    return result


def _records(client, mints, errors):
    # Resolve by mint, including pools for Fomo openings with no known execution venue.
    records = {}
    def fetch(batch):
        result = {}
        try:
            reply = client.get('/onchain/networks/solana/tokens/multi/' + ','.join(batch), {'include':'top_pools'})
            pools = {p['id']:p for p in reply.get('included', []) if p.get('type') == 'pool'}
            for token in reply['data']:
                info = token['attributes']
                mint = info['address']
                if mint not in batch:
                    continue
                refs = token.get('relationships', {}).get('top_pools', {}).get('data', [])
                available = []
                for ref in refs:
                    row = pools.get(ref['id'])
                    if not row or row['relationships']['base_token']['data']['id'] != 'solana_' + mint:
                        continue
                    a = row['attributes']
                    if solana_address(a['address']) and a.get('pool_created_at'):
                        available.append((a['address'], stamp(a['pool_created_at'])))
                result[mint] = (info.get('launchpad_details') or {}, available, info.get('image_url'))
        except (FetchError, KeyError, ValueError, AttributeError, TypeError):
            errors.append('metadata')
        return result
    for batch in ordered_map(fetch, (mints[i:i+30] for i in range(0, len(mints), 30)), workers=4):
        records.update(batch)
    return records


def pool_window(client, mint, pool, end, seconds):
    """Exact [start, end) window. The API uses inclusive timestamps at both ends."""
    seen, traders, ids = set(), set(), set()
    cursor = None
    for _ in range(PAGES):
        query = {'from':end-seconds, 'to':end-1, 'per_page':300}
        if cursor:
            query['cursor'] = cursor
        data = client.get('/onchain/networks/solana/pools/' + pool + '/trades/range', query)
        if not isinstance(data['data'], list):
            raise ValueError('Missing trades')
        for trade in data['data']:
            a = trade['attributes']
            if (not end-seconds <= stamp(a['block_timestamp']) < end or a.get('is_anomalous')
                    or mint not in (a['from_token_address'], a['to_token_address'])
                    or not a.get('tx_from_address') or not trade.get('id')):
                raise ValueError('Unverified pool row')
            ids.add(trade['id'])
            traders.add(a['tx_from_address'])
        cursor = data['meta']['next_cursor']
        if cursor is None:
            return {'from':iso(end-seconds), 'toExclusive':iso(end),
                    'wallets':len(traders), 'trades':len(ids)}
        if not isinstance(cursor, str) or not cursor or cursor in seen:
            raise ValueError('Non-advancing pool cursor')
        seen.add(cursor)
    raise ValueError('Incomplete pool history')


def _crowd(client, entry, pool, start, end):
    result, errors = [], []
    def sample(at, seconds):
        try:
            return pool_window(client, entry.mint, pool, at, seconds)
        except (FetchError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
            errors.append('incomplete-window')
            return None

    source = 'Fomo position opening' if entry.source == 'Fomo' else 'wallet buy'
    note = ('Distinct trader addresses in this single Solana pool before the ' + source +
            '. Pool activity is context, not the number of people or evidence of influence.')
    if entry.at - 60 >= start:
        before = sample(entry.at, 60)
        if before and before['wallets'] >= 50:
            result.append(_card('packed-house', entry, {'before':before}, note, pool))
    if entry.at - 300 >= start and entry.at + 30*DAY <= end:
        before = sample(entry.at, 300)
        if before and before['wallets'] >= 50:
            after = sample(entry.at + 30*DAY, 300)
            if after and 0 < after['wallets'] <= before['wallets']/2:
                result.append(_card('where-did-they-go', entry, {'before':before,'after':after},
                                    note + ' Equal five-minute windows, 30 days apart. Not a count of retained wallets.', pool))
    return result, errors


def historical_cards(model, client, *, report=None, dataset=None, fomo=None):
    """One candidate per idea. This stage does not choose the editorial deck."""
    period = model['period']
    start, end = stamp(period['from']), stamp(period['to'])
    groups = {}
    errors, cards = [], {}
    for source, rows in [('Wallet', _wallet(report, dataset)), ('Fomo', _fomo(fomo, start, end))]:
        grouped = defaultdict(list)
        for row in rows:
            grouped[row.mint].append(row)
        if grouped:
            groups[source] = grouped
    if not groups:
        return [], {'checkedMints':0,'checkedPools':0,'errors':[]}
    largest = max(groups.values(), key=len)
    if len(largest) >= 3:
        once = sum(len(g) == 1 for g in largest.values())
        first = min((e for g in largest.values() for e in g), key=lambda e:e.at)
        unit = 'observed Fomo position openings with swaps' if first.source == 'Fomo' else 'indexed wallet buy transactions'
        cards['collection'] = _card('collection', first, {'distinct':len(largest), 'once':once,
            'repeat':len(largest)-once, 'entries':sum(map(len, largest.values()))},
            'Distinct Solana mints in ' + unit + ' during this period. Counts are per mint, not ticker or balance.')

    ranked, active = [], []
    for group in groups.values():
        for rows in group.values():
            clean = sorted((e for e in rows if e.clean), key=lambda e:e.at)
            if not clean:
                continue
            ranked.append((len(clean), clean[-1].at-clean[0].at, clean[0]))
            active.extend(e for e in clean if e.open_at-e.at >= 7*DAY)
    ranked.sort(key=lambda item:(-item[0], -item[1], item[2].at, item[2].mint))
    active.sort(key=lambda e:(e.at,e.mint))
    entries = [row[2] for row in ranked]
    mints = list(dict.fromkeys(e.mint for e in entries[:30]+active+entries))[:MAX_MINTS]
    records = _records(client, mints, errors) if client else {}
    graduates, holds, pools = [], [], {}
    for entry in entries+active:
        launch, available, image = records.get(entry.mint, ({}, [], None))
        if image and entry.source == 'Wallet':
            meta = dataset['metadata'].setdefault(entry.token['asset'], {})
            if not meta.get('image_url'):
                meta['image_url'] = image
        for pool, created in available:
            if entry.source=='Wallet' and pool!=entry.pool:
                continue
            if entry.at>=max(start,created)+60:
                pools.setdefault(entry.mint, (entry,pool,max(start,created)))
                break
        try:
            grad = stamp(launch['completed_at'])
            dest = launch['migrated_destination_pool_address']
            if not launch.get('completed') or not solana_address(dest) or not start<=grad<end:
                continue
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
            continue
        delta = entry.at-grad
        # Fomo timestamps describe a position, not the exact block of a swap.
        # Avoid attributing a side of the migration on near-simultaneous events.
        if entry.source=='Fomo' and abs(delta)<60:
            continue
        if delta<0:
            graduates.append((entry,grad,dest))
        if abs(delta)<=3600 and entry.open_at-entry.at>=7*DAY and grad<=entry.open_at:
            holds.append((entry,grad,dest))
    for kind, choices in [('before-graduation',graduates),('early-still-here',holds)]:
        if not choices:
            continue
        entry,grad,pool = min(choices,key=lambda r:(abs(r[0].at-r[1]), r[0].at, r[0].mint))
        facts = {'graduatedAt':iso(grad),'offsetSeconds':entry.at-grad}
        if kind=='early-still-here':
            facts.update(openAt=iso(entry.open_at),daysOpen=(entry.open_at-entry.at)//DAY)
        note = ('CoinGecko launchpad completion versus an indexed wallet buy.' if entry.source=='Wallet'
                else 'CoinGecko launchpad completion versus a Fomo position opening, not a verified swap timestamp.')
        if kind=='early-still-here':
            note += ' Open at the dated snapshot, not necessarily today.'
        cards[kind] = _card(kind, entry, facts, note, pool)
    # Include a graduation-adjacent entry alongside frequently revisited mints.
    near = sorted(holds+graduates, key=lambda r:abs(r[0].at-r[1]))
    preferred = next((e.mint for e,_,_ in near if e.mint in pools), None)
    keys = list(dict.fromkeys(([preferred] if preferred else [])+list(pools)))
    shortlist = [pools[k] for k in keys[:MAX_POOLS]] if client else []
    samples = ordered_map(lambda pair:_crowd(client, *pair, end), shortlist, workers=3)
    crowd = []
    for rows, failures in samples:
        crowd.extend(rows)
        errors.extend(failures)
    for kind in ('packed-house','where-did-they-go'):
        choices = [c for c in crowd if c['kind']==kind]
        if choices:
            cards[kind] = max(choices,key=lambda c:c['values']['before']['wallets'])
    return [cards[k] for k in KINDS if k in cards], {
        'checkedMints':len(records),'checkedPools':len(shortlist),
        'mintLimitHit':len(set(e.mint for e in entries))>MAX_MINTS,'errors':errors}
