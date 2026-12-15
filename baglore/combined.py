"""Source-driven wallet/Pump/Fomo stories, without a personal fixture config."""
from copy import deepcopy
from datetime import datetime,timezone
import math
import re
import json
from zoneinfo import ZoneInfo

from .common import stamp
from .special_editions import apply_special_editions
from .fomo_wrap import build_fomo_wrap, token as fomo_token
from .identity import solana_address
from .social import UUID


class InsufficientData(ValueError):
    pass


def owned_fomo_source(source):
    result=deepcopy(source);uid=source['profile']['id'];unique={}
    for row in list(source.get('topTheses',[]))+list(source.get('details',{}).values()):
        comment=row.get('comment') or {}
        if (row.get('userId')==uid and comment.get('userId')==uid
                and comment.get('tradeId')==row.get('trade',{}).get('id') and comment.get('id')):
            unique[comment['id']]=row
    result['topTheses']=sorted(unique.values(),key=lambda row:(
        4<=len(str(row['comment'].get('comment','')).split())<=25,
        row['comment'].get('numLikes') or 0,len(str(row['comment'].get('comment','')).split())),reverse=True)
    return result


def pump_moment(source, period, metadata):
    uid=source.get('profileId');profile=source.get('profile',{})
    if source.get('platform')!='pump' or not UUID.fullmatch(str(uid)) or profile.get('userId')!=uid:
        raise ValueError('Invalid Pump profile identity')
    start,end=stamp(period['from']),stamp(period['to']);rows=[]
    for row in source.get('callouts',[]):
        owner=(row.get('author') or {}).get('userId') or row.get('user_uuid')
        if owner!=uid:raise ValueError('Pump callout belongs to a different profile')
        if start<=row['createdAt']/1000<end:rows.append(row)
    eligible=[]
    for row in rows:
        if row.get('chain') not in (None,'solana') or not solana_address(row.get('coinMint')):continue
        peak=row.get('maxMultiplier')
        if type(peak) not in (int,float) or not math.isfinite(peak) or peak<1:continue
        if not isinstance(row.get('maxMultiplierAt'),(str,int,float)):continue
        try:peak_at=stamp(row['maxMultiplierAt'])
        except (TypeError,ValueError):continue
        if not row['createdAt']/1000<=peak_at<end:continue
        if any(type(row.get(k)) not in (int,float) or not math.isfinite(row[k]) or row[k]<=0
               for k in ('calloutPriceUsd','maxPriceUsd')):continue
        eligible.append(row)
    if not eligible:return None,len(rows)
    best=max(eligible,key=lambda r:r['maxMultiplier']);mint=best['coinMint'];info=metadata.get('solana:'+mint,{})
    label='$'+info['symbol'] if info.get('symbol') else mint[:5]+'…'+mint[-4:]
    complete=bool(source['coverage'].get('calloutsComplete'))
    period_complete=complete and len(eligible)==len(rows)
    card={'id':'moment-7','number':7,'kind':'best-call','theme':'plum',
          'title':'Your call that aged best' if period_complete else 'A call worth remembering',
          'description':'Your call, then the climb.','platform':'Pump','sourceLabel':'Pump',
          'recapLabel':'Best public call' if period_complete else 'Public call',
          'subjectHandle':'@'+profile['username'] if profile.get('username') else (profile.get('canonical_svm_wallet') or '')[:4]+'…',
          'token':{'asset':'solana:'+mint,'label':label},
          'values':{'peak':best['maxMultiplier'],'price':best['calloutPriceUsd'],'peakPrice':best['maxPriceUsd'],
                    'quote':re.sub(r'https?://\S+','',best.get('thesis') or '').strip(),'at':best['createdAt']/1000,
                    'peakAt':best['maxMultiplierAt'],'calls':len(rows),'archiveComplete':complete},
          'receipts':[{'url':f"https://pump.fun/callouts/{mint}/{best['calloutId']}",'label':'Public Pump call',
                       'at':datetime.fromtimestamp(best['createdAt']/1000,timezone.utc).isoformat()}],
          'sourceNote':f"Highest qualifying reported peak among {len(eligible)} supported calls in {len(rows)} returned period-matched calls. "
                       +('The available callout cursor was exhausted. ' if complete else 'The callout archive is partial. ')
                       +'Peak times must fall within the report. These are historical price multiples, not realized wallet profit.'}
    return card,len(rows)


def build_combined_wrap(wallet, pump=None, fomo=None, *, slug=None, metadata=None, period=None):
    """The selected wallet is one ledger. Public profiles remain separate sources."""
    if not wallet and not fomo:raise ValueError('A wallet snapshot or Fomo profile is required')
    if fomo:
        if (fomo.get('platform')!='fomo' or not UUID.fullmatch(str(fomo.get('profile',{}).get('id','')))
                or fomo['profile'].get('private')):raise ValueError('Invalid public Fomo profile')
    bounds=wallet['period'] if wallet else period
    if not bounds:raise ValueError('Provide a report period')
    if wallet and not pump and not fomo:
        result=deepcopy(wallet)
        if len(result['cards'])==2:raise InsufficientData('No indexed trading moments in this period')
        result['sourceType']='wallet';result['walletLabel']='Wallet'
        if slug:result['id']=slug
        return result
    report_year=datetime.fromtimestamp(stamp(bounds['from']),ZoneInfo(bounds['timezone'])).year
    native=build_fomo_wrap(owned_fomo_source(fomo),year=report_year,include_candidates=True,
                           period=bounds,allow_empty=True) if fomo else None
    if not wallet:
        if not native or native['stats']['positions']==0 and not any(c['kind'] in ('fomo-people', 'special-edition') for c in native['cards']):
            raise InsufficientData('No supported positions or social moments in this period')
        result=deepcopy(native)
        if slug:result['id']=slug
        return result
    result=deepcopy(wallet);metadata=deepcopy(metadata or {})
    if fomo:
        for row in fomo.get('closedPositions',[])+list(fomo.get('details',{}).values()):
            info=fomo_token(row['trade'])
            if info and info['label'].startswith('$'):metadata.setdefault(info['asset'],{}).setdefault('symbol',info['label'][1:])
    for card in result['cards']:
        if card.get('token') and card['token']['label'].startswith('$'):
            info=card['token'];metadata.setdefault(info['asset'],{}).setdefault('symbol',info['label'].lstrip('$'))
    call,count=pump_moment(pump,bounds,metadata) if pump else (None,0)
    address=result['profile']['wallet']
    pump_wallet=(pump or {}).get('profile',{}).get('canonical_svm_wallet') or (pump or {}).get('profile',{}).get('address')
    label='Pump wallet' if pump_wallet==address else 'Wallet'
    result['walletLabel']=label
    for card in result['cards']:
        card['walletLabel']=label;card['sourceLabel']=label+' · Solana'
        if card['id'] not in ('cover','summary'):
            card['subjectHandle']='@'+pump['profile']['username'] if pump_wallet==address and pump['profile'].get('username') else result['profile']['walletShort']
    result['stats']['swapLabel']=label+' swaps'
    links=[{'name':label,'url':'https://solscan.io/account/'+address}]
    if pump:
        pp=pump['profile'];handle=pp.get('username') or pump['profileId']
        links.append({'name':'Pump · @'+handle,'url':'https://pump.fun/profile/'+handle})
        if pump['coverage'].get('calloutsComplete'):result['stats']['publicCalls']=count
    if fomo:links+=native['profile']['links']
    pump_name=pump['profile'].get('username') or result['profile']['name'] if pump else result['profile']['name']
    primary=native['profile'] if native else {'name':pump_name,'handle':'@'+pump_name,'id':pump['profileId'],'platform':'pump'} if pump else result['profile']
    result['profile'].update({k:v for k,v in primary.items() if k in ('id','name','handle','initials','platform')})
    result['profile']['links']=links
    result['profile']['initials']=result['profile']['name'][:1].upper()
    cards=[c for c in result['cards'] if c['id']!='summary']
    if call:cards.append(call)
    if native:
        for card in native['cards']:
            if card['id'] in ('cover','summary'):continue
            if card['kind'] in ('fomo-thesis','fomo-people'):card['personalIdentityRelevant']=True
            if card['kind']=='fomo-thesis':card['values']['showEngagement']=(card['values'].get('likes') or 0)>0
            cards.append(card)
        result['stats'].update(fomoPositions=native['stats']['positions'],fomoTokens=native['stats']['tokens'])
    summary=next(c for c in result['cards'] if c['id']=='summary')
    result['cards']=cards+[summary];result['defaultSelection']=[c['id'] for c in result['cards']]
    result['sourceType']='personal' if pump or fomo else 'wallet'
    source_names=([label] if wallet else [])+(['Pump'] if pump else [])+(['Fomo'] if fomo else [])
    for card in (cards[0],summary):card['sourceLabel']=' / '.join(source_names)
    cards[0]['description']='Your wallet and public profiles, in one story.'
    if not result['stats']['swaps']:
        grid=[]
        if pump and pump['coverage'].get('calloutsComplete'):grid.append({'value':count,'label':'public Pump calls'})
        if native:grid.extend([{'value':native['stats']['positions'],'label':'Fomo positions closed'}, {'value':native['stats']['tokens'],'label':'Fomo tokens'}])
        cards[0]['statsGrid']=grid[:4];cards[0]['coverCopy']='Your profiles. Your calls. Your people.'
    result['profileSources']={key:{'profileId':source.get('profileId') or source['profile']['id'],
        'snapshotAt':source.get('snapshotAt'),'ingestion':source.get('ingestion',{})}
        for key,source in [('pump',pump),('fomo',fomo)] if source}
    note=f"Wallet calculations cover only {label.lower()} {address} during the dates shown. "
    if not result['stats']['swaps']:note+='CoinGecko returned no indexed trades for that wallet; this does not establish absence of activity in other accounts. '
    if pump_wallet and pump_wallet!=address:note+='The supplied wallet differs from the Pump profile wallet; their ledgers were not merged. '
    if native:note+=f"Fomo contributes {native['stats']['positions']} returned period-matched positions, reported by Fomo. "
    note+='Profile links were supplied together; a shared human owner is not independently established. Follow edges are an observed subset. Provider results and wallet P&L are not added together.'
    result['coverage'].update(label='Wallet and public profile snapshots',note=note,
        source='CoinGecko indexed Solana wallet activity'+(', public Pump calls' if pump else '')+(', public Fomo records' if fomo else ''),
        networkLabel=native['coverage']['networkLabel'] if native else 'Solana',
        financialNote=label+' figures are calculated gross results for the indexed Solana wallet. Fomo figures, when present, are separately labeled provider results; there is no combined P&L.')
    if slug:result['id']=slug
    if not any(c['kind'] not in ('cover','summary','fomo-audience') for c in result['cards']):
        raise InsufficientData('No supported trading or social moments in this period')
    # Keep the bounded decision pool focused if a very active account qualifies
    # for many alternate position stories. This does not truncate source history.
    ordinary = [c for c in result['cards'] if c['kind'] != 'special-edition']
    if len(ordinary)>36:
        priority=['cover','moment-7','fomo-thesis','fomo-reciprocal','fomo-audience','fomo-toughest',
                  'moment-1','moment-4','moment-15','moment-16','moment-17','moment-19','summary']
        ranked=sorted(enumerate(ordinary),key=lambda pair:(
            priority.index(pair[1]['id']) if pair[1]['id'] in priority else len(priority),
            pair[0]))
        keep={c['id'] for _,c in ranked[:36]}
        result['coverage']['omittedAlternateCandidates']=len(ordinary)-36
        result['cards']=[c for c in result['cards'] if c['id'] in keep or c['kind'] == 'special-edition']
    apply_special_editions(result)
    from .editorial import assemble
    return assemble(result,[{'id':c['id'],'value':3,'distinct':3,'fit':1,'copy':'original'} for c in result['cards']])


def bounded_candidates(model):
    """Fit real card text and questions before spending on a decision request."""
    from .editorial import candidate_state,questions_for,MODEL,MAX_BYTES,MAX_CANDIDATES,assemble,editorial_cards
    from .history_cards import KINDS
    result=deepcopy(model);omitted=0
    protected={'cover','summary','moment-7','fomo-thesis','fomo-reciprocal','fomo-audience','fomo-toughest',*KINDS}
    while True:
        if len(editorial_cards(result))<=MAX_CANDIDATES:
            payload={'model':MODEL,'state':candidate_state(result),'questions':questions_for(result)}
            if len(json.dumps(payload,ensure_ascii=False).encode())<=MAX_BYTES-1000:break
        alternate=next((c for c in reversed(result['cards']) if c['id'] not in protected and
                        c['id'].startswith(('fomo-returning-','fomo-thesis-','fomo-gain-','fomo-loss-'))),None)
        remove=alternate or next((c for c in reversed(result['cards']) if c['id'] not in protected and c['kind'] != 'special-edition' and c['id'] not in result['defaultSelection']),None)
        remove=remove or next((c for c in reversed(result['cards']) if c['id'] not in protected and c['kind'] != 'special-edition'),None)
        if remove is None:raise ValueError('The supported candidate set cannot fit the editorial budget')
        result['cards']=[c for c in result['cards'] if c['id']!=remove['id']];omitted+=1
        result['defaultSelection']=[x for x in result['defaultSelection'] if x!=remove['id']]
        result['coverage']['omittedAlternateCandidates']=model['coverage'].get('omittedAlternateCandidates',0)+omitted
    if omitted:result=assemble(result,[{'id':c['id'],'value':3,'distinct':3,'fit':1,'copy':'original'} for c in result['cards']])
    return result
