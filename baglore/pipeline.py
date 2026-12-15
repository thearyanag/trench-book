"""One bounded orchestration path for arbitrary wallet and public profiles."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from decimal import getcontext, localcontext
import hashlib
import json
import re
import uuid
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .access import credentials
from .analysis import analyze
from .combined import build_combined_wrap, bounded_candidates
from .common import iso, json_safe, stamp
from .concurrency import Timeline
from .enrich import enrich
from .fomo_session import FomoSession
from .identity import profile_reference, public_pump_profile, solana_address
from .history_cards import historical_cards
from .ingest import CoinGecko, FetchError, coingecko_key, fetch_dataset
from .social import SOCIAL_GATES, SocialClient, atomic_json, collect_fomo, collect_pump, now
from .viewmodels import build_wrap


def generation_options(options):
    allowed={'platform','wallet','pump','fomo','from','to','timezone','refresh','editorial','budgets','maxPages','maxAssets'}
    if not isinstance(options,dict) or set(options)-allowed:raise ValueError('Unsupported wrap generation option')
    zone=options.get('timezone','Asia/Kolkata')
    if (not isinstance(zone,str) or len(zone)>80 or zone.startswith(('posix/','right/'))
            or zone!='UTC' and not re.fullmatch(r'[A-Za-z_+-]+/[A-Za-z_+0-9/-]+',zone)):
        raise ValueError('Use UTC or an IANA report timezone')
    try:tz=ZoneInfo(zone)
    except (ZoneInfoNotFoundError,TypeError,ValueError):raise ValueError('Invalid report timezone') from None
    start=options.get('from') or datetime(datetime.now(tz).year,1,1,tzinfo=tz).isoformat()
    end=options.get('to','snapshot')
    if not isinstance(start,str) or not isinstance(end,str):raise ValueError('Use ISO date strings for the report period')
    try:
        begin=stamp(start);finish=stamp(end) if end!='snapshot' else datetime.now(timezone.utc).timestamp()
        if not 0<finish-begin<=370*86400:raise ValueError('Report period must be positive and at most one year')
    except (TypeError,ValueError):raise ValueError('Use a valid report period of at most one year') from None
    if end!='snapshot' and finish>datetime.now(timezone.utc).timestamp()+60:
        raise ValueError('The report end is in the future; use snapshot for current coverage')
    wallet=options.get('wallet')
    if isinstance(wallet,str):wallet=wallet.strip()
    if wallet is not None and not solana_address(wallet):raise ValueError('Provide a Solana wallet address; EVM wallet ingestion is not enabled')
    pump=profile_reference(options['pump'],'pump') if options.get('pump') else None
    fomo=profile_reference(options['fomo'],'fomo') if options.get('fomo') else None
    if not any((wallet,pump,fomo)):raise ValueError('Provide a wallet or public profile')
    for flag in ('refresh','editorial'):
        if type(options.get(flag,True)) is not bool:raise ValueError('Use boolean generation flags')
    budgets={'coingecko':160,'pump':100,'fomo':200}
    given=options.get('budgets',{})
    if not isinstance(given,dict) or set(given)-set(budgets):raise ValueError('Invalid provider budgets')
    budgets.update(given)
    if any(type(n) is not int or not 1<=n<=300 for n in budgets.values()):raise ValueError('Provider budgets must be 1–300 requests')
    pages,assets=options.get('maxPages',200),options.get('maxAssets',8)
    if type(pages) is not int or not 1<=pages<=200 or type(assets) is not int or not 1<=assets<=16:
        raise ValueError('Use 1–200 pages and 1–16 enriched assets')
    return {'platform':'combined','wallet':wallet,'pump':pump,'fomo':fomo,'from':iso(begin),
            'to':iso(finish) if end!='snapshot' else 'snapshot','timezone':zone,'refresh':options.get('refresh',True),
            'editorial':options.get('editorial',True),'budgets':budgets,'maxPages':pages,'maxAssets':assets}


def generate_wrap(root, options, progress=None, *, env_file=None):
    with localcontext() as context:
        context.prec=50
        return _generate(Path(root),generation_options(options),progress or (lambda **_:None),env_file)


def _collect(root, options, progress, timing, env_file=None):
    env=Path(env_file) if env_file else root/'.env.local';clients={};context=getcontext().copy()

    def pump_source():
        with localcontext(context):
            client=SocialClient('pump',root/'.cache/pump',options['budgets']['pump'],options['refresh'],headers=credentials('pump',env),rate_gate=SOCIAL_GATES['pump'])
            with timing.span('pump-profile'):
                resolution=public_pump_profile(options['pump'],root/'.cache/pump-profiles',options['refresh'],client._reserve_request)
            with timing.span('pump'):
                source=collect_pump(client,resolution['userId'],max_pages=options['maxPages'],tailer_calls=0)
                if resolution.get('username') and str(source['profile'].get('username','')).casefold()!=resolution['username'].casefold():
                    raise FetchError('Pump username changed during profile resolution')
            return source,client,resolution

    def fomo_source():
        with localcontext(context),timing.span('fomo'):
            client=SocialClient('fomo',root/'.cache/fomo',options['budgets']['fomo'],options['refresh'],
                                headers=credentials('fomo',env),session=FomoSession(env),rate_gate=SOCIAL_GATES['fomo'])
            return collect_fomo(client,options['fomo'],max_pages=options['maxPages']),client

    pump=fomo=dataset=resolution=None
    with ThreadPoolExecutor(max_workers=2,thread_name_prefix='baglore-source') as sources:
        pump_task=sources.submit(pump_source) if options['pump'] else None
        fomo_task=sources.submit(fomo_source) if options['fomo'] else None
        progress(phase='pump' if pump_task else 'fomo' if fomo_task else 'resolving',progress=8)
        address=options['wallet']
        if not address and pump_task:
            pump,clients['pump'],resolution=pump_task.result()
            address=pump['profile'].get('canonical_svm_wallet') or pump['profile'].get('address')
            if not solana_address(address):raise ValueError('This Pump profile has no verified Solana wallet; provide one explicitly')
        if fomo_task and fomo_task.done():
            fomo,clients['fomo']=fomo_task.result()
        if address:
            progress(phase='wallet',progress=42)
            client=CoinGecko(coingecko_key(env),root/'.cache/coingecko',options['budgets']['coingecko'],options['refresh']);clients['coingecko']=client
            with timing.span('wallet-history'):
                try:
                    dataset=fetch_dataset(client,address,options['from'],options['to'],timezone=options['timezone'],max_pages=options['maxPages'])
                except FetchError as error:
                    if options['to']!='snapshot' or str(error)!='No dated balance snapshot available':raise
                    dataset=fetch_dataset(client,address,options['from'],iso(datetime.now(timezone.utc).timestamp()),
                                          timezone=options['timezone'],max_pages=options['maxPages'])
                    dataset['coverage']['closing_snapshot_unavailable']=True
            progress(phase='enriching' if not fomo_task or fomo_task.done() else 'wallet',progress=62)
            with timing.span('price-enrichment'):
                dataset=enrich(client,dataset,max_assets=options['maxAssets'])
        if pump_task and pump is None:
            pump,clients['pump'],resolution=pump_task.result()
        if fomo_task and fomo is None:
            fomo,clients['fomo']=fomo_task.result()
        if dataset:progress(phase='enriching',progress=62)
    return pump,fomo,dataset,address,clients,resolution


def _generate(root, options, progress, env_file=None):
    timing=Timeline();wallet=report=None
    progress(phase='resolving',progress=3)
    pump,fomo,dataset,address,clients,resolution=_collect(root,options,progress,timing,env_file)
    if address:
        if pump:
            client=clients['coingecko']
            # Look up call tokens by exact mint, including a call never traded by
            # the selected wallet. Missing metadata retains the address fallback.
            mints=list(dict.fromkeys(c['coinMint'] for c in sorted(pump['callouts'],key=lambda c:c.get('maxMultiplier') if type(c.get('maxMultiplier')) in (int,float) else 0,reverse=True)
                                   if solana_address(c.get('coinMint'))))[:options['maxAssets']]
            if mints:
                try:
                    with timing.span('pump-token-metadata'):
                        body=client.get('/onchain/networks/solana/tokens/multi/'+quote(','.join(mints),safe=','))
                    for row in body.get('data',[]):
                        a=row['attributes'];dataset['metadata'].setdefault('solana:'+a['address'],{}).update(
                            {k:a.get(k) for k in ('symbol','name','image_url','decimals','coingecko_coin_id')})
                except FetchError:
                    dataset.setdefault('enrichment',{}).setdefault('errors',[]).append({'kind':'pump-call-metadata','reason':'Metadata unavailable within the request budget'})
        with timing.span('wallet-calculation'):
            report=json_safe(analyze(dataset));dataset=json_safe(dataset)
        name=(fomo or {}).get('profile',{}).get('userHandle') or (pump or {}).get('profile',{}).get('username') or address[:4]+'…'+address[-4:]
        wallet=build_wrap(report,dataset,'pending',name)
        zone=ZoneInfo(options['timezone'])
        begin=datetime.fromtimestamp(stamp(wallet['period']['from']),zone)
        stop=datetime.fromtimestamp(stamp(wallet['period']['to']),zone)
        wallet['period']['label']=begin.strftime('%b %-d')+' – '+stop.strftime('%b %-d, %Y')
        period=wallet['period']
    else:
        stop=options['to'] if options['to']!='snapshot' else fomo['snapshotAt']
        period={'from':options['from'],'to':stop,'timezone':options['timezone']}
    progress(phase='assembling',progress=76)
    identity={'wallet':address,'pump':pump['profileId'] if pump else None,'fomo':fomo['profile']['id'] if fomo else None,'period':period}
    # Separate fresh concurrent snapshots even when profile IDs and the provider's
    # closing-balance timestamp match. A later job must not overwrite this result.
    slug='wrap-'+(uuid.uuid4().hex if options['refresh'] else hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:32])
    model=build_combined_wrap(wallet,pump,fomo,slug=slug,metadata=(dataset or {}).get('metadata'),period=period)
    if dataset and dataset['coverage'].get('closing_snapshot_unavailable'):
        model['coverage']['closingSnapshotAvailable']=False
        model['coverage']['note']+=' No dated closing balance was available; unsupported inventory and financial moments remain excluded.'
    history = None
    if options['editorial']:
        with timing.span('historical-moments'):
            cg=clients.get('coingecko')
            if cg is None and fomo:
                try:
                    key=coingecko_key(Path(env_file) if env_file else root/'.env.local')
                except FetchError:
                    # A Fomo-only wrap can still tell its non-market stories.
                    key=None
                if key:
                    cg=clients['coingecko']=CoinGecko(key,root/'.cache/coingecko',options['budgets']['coingecko'],options['refresh'])
            additions,history=historical_cards(model,cg,report=report,dataset=dataset,fomo=fomo)
            summary=next(i for i,c in enumerate(model['cards']) if c['id']=='summary')
            model['cards'][summary:summary]=additions
        model=bounded_candidates(model)
    from .artwork import cache_fomo_artwork, cache_wallet_artwork
    artwork={}
    with timing.span('artwork'):
        if fomo:artwork['fomo']=cache_fomo_artwork(fomo,model,root/'web')
        if dataset:artwork['wallet']=cache_wallet_artwork(dataset,model,root/'web',pump)
    ingestion={key:{'requests':client.requests,'cacheHits':getattr(client,'hits',0)} for key,client in clients.items()}
    model['generation']={'snapshotAt':now(),'inputs':identity,'ingestion':ingestion,'resolution':resolution,
                         'sourceScope':'One selected Solana wallet ledger; public profile results retain their own source.'}
    if history is not None:model['generation']['historicalMoments']=history
    progress(phase='editing',progress=88)
    editorial={'status':'disabled','requests':0}
    if options['editorial']:
        from .editorial import curate_if_configured
        with timing.span('editorial'):
            editorial=curate_if_configured(model,root,env_file=env_file)
    bundle=root/'.cache/generated-sources'/slug
    for name,value in [('wallet-dataset',dataset),('pump',pump),('fomo',fomo)]:
        if value is not None:atomic_json(bundle/(name+'.json'),value)
    atomic_json(root/'.cache/wraps'/(slug+'.json'),model)
    receipt={'wrapId':slug,'wrapUrl':'/?wrap='+slug,'ingestion':ingestion,'editorial':editorial,
             'artwork':artwork,'period':period,'candidates':len(model['cards']),'wallet':address,
             'profileIds':{k:v for k,v in identity.items() if k in ('pump','fomo') and v}}
    receipt['timings']=timing.snapshot()
    cg=clients.get('coingecko')
    if isinstance(getattr(cg,'request_timings',None),list):
        receipt['timings']['coingecko']={'maxConcurrentRequests':cg.max_workers,'requestsPerMinute':cg.gate.per_minute,
                                         'observedPeakConcurrency':cg.peak_concurrency,
                                         'requests':cg.request_timings}
    atomic_json(bundle/'generation.json',receipt)
    progress(phase='complete',progress=100)
    return receipt
