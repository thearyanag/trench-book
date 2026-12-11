import argparse
import json
import getpass
import sys
from pathlib import Path

from .analysis import analyze
from .common import json_safe
from .ingest import CoinGecko, fetch_dataset
from .enrich import enrich
from .viewmodels import build_wrap
from .social import SocialClient, collect_fomo, collect_pump, credentials, atomic_json
from .ingest import FetchError
from .access import AccessRequired, RetryLater, save_credential
from .fomo_session import FomoSession


def key_from_file(path):
    from .ingest import coingecko_key
    return coingecko_key(path)


def main():
    parser=argparse.ArgumentParser(description="Trenchbook spot-wallet ledger and card calculations")
    commands=parser.add_subparsers(dest="command",required=True)
    generate=commands.add_parser('generate-wrap',help='Generate a wrap from arbitrary wallet and public profile inputs')
    generate.add_argument('--wallet');generate.add_argument('--pump');generate.add_argument('--fomo')
    generate.add_argument('--from',dest='from_date');generate.add_argument('--to',default='snapshot')
    generate.add_argument('--timezone',default='Asia/Kolkata');generate.add_argument('--cached',action='store_true')
    generate.add_argument('--no-editorial',action='store_true');generate.add_argument('--max-pages',type=int,default=200)
    generate.add_argument('--max-assets',type=int,default=8)
    generate.add_argument('--coingecko-budget',type=int,default=160);generate.add_argument('--pump-budget',type=int,default=100)
    generate.add_argument('--fomo-budget',type=int,default=200)
    replay=commands.add_parser('build-combined',help='Replay the generic assembler from saved, source-backed snapshots')
    replay.add_argument('--wallet-dataset');replay.add_argument('--pump-source');replay.add_argument('--fomo-source')
    replay.add_argument('--from',dest='from_date');replay.add_argument('--to');replay.add_argument('--timezone',default='Asia/Kolkata')
    replay.add_argument('--output',required=True)
    curate = commands.add_parser("curate", help="Select verified cards and approved headlines with Perplexity Decider")
    curate.add_argument("--wrap", required=True)
    curate.add_argument("--key-file", default=".env.local")
    curate.add_argument("--refresh", action="store_true", help="Request fresh decisions instead of reusing an identical snapshot")
    curate.add_argument("--dry-run", action="store_true", help="Inspect the bounded request without calling a model")
    curate.add_argument("--output", help="Save the public edited wrap model for inspection")
    recover=commands.add_parser('recover-wrap',help='Finish a failed account-owned job using an already completed saved-data editorial replay')
    recover.add_argument('--job',required=True);recover.add_argument('--source',required=True)
    recover.add_argument('--apply',action='store_true',help='Save to the original requester; without this flag only validate the recovery')
    configure = commands.add_parser("configure-access", help="Store a provider credential locally without command-line or chat exposure")
    configure.add_argument("--platform", choices=["pump", "fomo"], required=True)
    configure.add_argument("--kind", choices=["api-key", "cookie", "access-token"], required=True)
    configure.add_argument("--key-file", default=".env.local")
    check = commands.add_parser("check-access", help="Make one fresh direct HTTP read; never uses a browser or cached response")
    check.add_argument("--platform", choices=["pump", "fomo"], required=True)
    check.add_argument("--key-file", default=".env.local")
    renew = commands.add_parser("renew-access", help="Renew the enrolled Fomo session directly over HTTP; no browser")
    renew.add_argument("--platform", choices=["fomo"], required=True)
    renew.add_argument("--key-file", default=".env.local")
    enroll = commands.add_parser("enroll-fomo-session", help="Verify and enroll a fresh privately captured Fomo SDK renewal exchange")
    enroll.add_argument("--bootstrap", required=True)
    enroll.add_argument("--key-file", default=".env.local")
    for platform in ["fomo", "pump"]:
        social = commands.add_parser("collect-" + platform, help="Collect verified public " + platform + " API data")
        social.add_argument("--handle" if platform == "fomo" else "--user-id", required=True)
        social.add_argument("--cache", default=".cache/" + platform)
        social.add_argument("--max-requests", type=int, default=200)
        social.add_argument("--max-pages", type=int, default=200 if platform == "fomo" else 100)
        social.add_argument("--refresh", action="store_true")
        social.add_argument("--output", help="Defaults to outputs/social/PLATFORM/PROFILE.json, automatically discovered by the card UI")
        social.add_argument("--key-file", default=".env.local")
        social.add_argument("--browser", action="store_true", help="Queue public JSON reads through an already signed-in browser; exports no credentials")
        social.add_argument("--no-editorial", action="store_true", help="Collect data without requesting optional card-selection decisions")
        social.add_argument("--bridge-port", type=int, default=8767)
        if platform == "fomo":
            social.add_argument("--detail-count", type=int, default=8)
            social.add_argument("--no-graph", action="store_true")
            social.add_argument("--trade-id", action="append", default=[], help="Supplemental public trade UUID, checked against the target user")
        else:
            social.add_argument("--tailer-calls", type=int, default=5)
    fetch=commands.add_parser("fetch",help="Read and cache wallet history; snapshot mode also reconciles opening quantities")
    fetch.add_argument("--wallet",required=True);fetch.add_argument("--from",dest="from_date",required=True)
    fetch.add_argument("--to",default="snapshot");fetch.add_argument("--timezone",default="UTC")
    fetch.add_argument("--key-file",default=".env.local");fetch.add_argument("--cache",default=".cache/coingecko")
    fetch.add_argument("--max-requests",type=int,default=100);fetch.add_argument("--max-pages",type=int,default=100)
    fetch.add_argument("--output",required=True)
    fetch.add_argument("--refresh",action="store_true",help="Fetch a new snapshot instead of replaying the cached run")
    enrich_cmd=commands.add_parser("enrich",help="Fetch token labels/categories and observed execution-pool candles")
    enrich_cmd.add_argument("dataset");enrich_cmd.add_argument("--key-file",default=".env.local")
    enrich_cmd.add_argument("--cache",default=".cache/coingecko");enrich_cmd.add_argument("--max-requests",type=int,default=60)
    enrich_cmd.add_argument("--max-assets",type=int,default=8);enrich_cmd.add_argument("--output",required=True)
    calculate=commands.add_parser("analyze",help="Calculate supported cards with eligibility reasons")
    calculate.add_argument("dataset");calculate.add_argument("--participants",help="JSON list of public trader reports; no signup or permission flag required")
    calculate.add_argument("--output",required=True)
    args=parser.parse_args()
    if args.command=='recover-wrap':
        import os
        from .recovery import recover_wrap
        if os.environ.get('BAGLORE_DURABLE_STORAGE') == '1':
            from .storage import configure
            configure(Path(__file__).resolve().parents[1])
        try:
            print(json.dumps(recover_wrap(Path(__file__).resolve().parents[1],args.job,args.source,args.apply)))
        except (OSError,ValueError,RuntimeError,KeyError) as error:
            parser.exit(2,str(error)+'\n')
        return
    if args.command=='generate-wrap':
        from .pipeline import generate_wrap
        options={'wallet':args.wallet,'pump':args.pump,'fomo':args.fomo,'from':args.from_date,'to':args.to,
                 'timezone':args.timezone,'refresh':not args.cached,'editorial':not args.no_editorial,
                 'maxPages':args.max_pages,'maxAssets':args.max_assets,
                 'budgets':{'coingecko':args.coingecko_budget,'pump':args.pump_budget,'fomo':args.fomo_budget}}
        try:
            result=generate_wrap(Path(__file__).resolve().parents[1],options,
                                 progress=lambda **values:print(json.dumps({'progress':values}),flush=True))
            print(json.dumps(result),flush=True)
        except (FetchError,ValueError) as error:parser.exit(1,str(error)+'\n')
        return
    if args.command=='build-combined':
        from .combined import build_combined_wrap
        from .common import stamp,iso
        import hashlib
        def read(path):return json.loads(Path(path).read_text()) if path else None
        dataset,pump,fomo=read(args.wallet_dataset),read(args.pump_source),read(args.fomo_source)
        try:
            if dataset is None and fomo is None:raise ValueError('Replay needs a wallet dataset or Fomo source')
            wallet=build_wrap(json_safe(analyze(dataset)),dataset,'pending','Wallet') if dataset else None
            end=args.to or (fomo or pump or {}).get('snapshotAt')
            period=wallet['period'] if wallet else {'from':args.from_date or end[:4]+'-01-01T00:00:00Z','to':end,'timezone':args.timezone}
            slug='wrap-'+hashlib.sha256(json.dumps({'wallet':wallet['profile']['wallet'] if wallet else None,
                'pump':(pump or {}).get('profileId'),'fomo':(fomo or {}).get('profile',{}).get('id'),'period':period},sort_keys=True).encode()).hexdigest()[:32]
            model=build_combined_wrap(wallet,pump,fomo,slug=slug,metadata=(dataset or {}).get('metadata'),period=period)
            atomic_json(args.output,model)
            print(json.dumps({'output':args.output,'wrapId':slug,'selected':model['defaultSelection']}))
        except (FetchError,ValueError) as error:parser.exit(1,str(error)+'\n')
        return
    if args.command == "curate":
        from .ui import get_wrap, ROOT, wrap_ids
        from .editorial import Editor, EditorialError, MODEL, ENDPOINT, candidate_state, questions_for, api_key
        try:
            if args.wrap not in wrap_ids():
                parser.exit(1, "Choose an existing collected wrap.\n")
            model = get_wrap(args.wrap, editorial=False)
            if args.dry_run:
                request = {"model": MODEL, "state": candidate_state(model), "questions": questions_for(model)}
                print(json.dumps({"model": MODEL, "endpoint": ENDPOINT, "candidates": len(model["cards"]),
                                  "questions": len(request["questions"]), "requestBytes": len(json.dumps(request, ensure_ascii=False).encode()),
                                  "keyConfigured": bool(api_key(args.key_file)), "requests": 0, "webGrounding": False}))
                return
            result = Editor(ROOT, args.key_file).curate(model, refresh=args.refresh)
            if args.output:
                atomic_json(args.output, result)
            print(json.dumps({"wrap": args.wrap, "editorial": result["editorial"], "selectedCards": result["defaultSelection"]}))
        except EditorialError as error:
            print(json.dumps({"status": error.code, "message": str(error)}))
            parser.exit(1)
        return
    if args.command == "configure-access":
        try:
            if not sys.stdin.isatty():
                parser.exit(1, "Run configure-access in a local terminal for hidden input, or supply provider secrets through the server environment.\n")
            value = getpass.getpass("Provider credential (hidden): ")
            name = save_credential(args.platform, args.kind, value, args.key_file)
            print(json.dumps({"saved": name, "file": args.key_file, "mode": "0600"}))
        except (FetchError, ValueError) as error:
            parser.exit(1, str(error) + "\n")
        return
    if args.command == "check-access":
        session = FomoSession(args.key_file) if args.platform == "fomo" else None
        client = SocialClient(args.platform, Path(".cache") / args.platform, max_requests=2, refresh=True,
                              headers=credentials(args.platform, args.key_file), session=session)
        try:
            path = "/users/936ac682-5d62-4d1d-a749-1caeabe05860" if args.platform == "pump" else "/v2/users/userHandle/frankdegods"
            client.get(path)
            print(json.dumps({"platform": args.platform, "provider": client.provider, "status": "verified", "requests": client.requests, "cacheHits": client.hits}))
        except AccessRequired as error:
            print(json.dumps({"platform": args.platform, "status": "authentication-required", "access": error.public(), "requests": client.requests}))
            parser.exit(1)
        except FetchError as error:
            print(json.dumps({"platform": args.platform, "status": "failed", "error": str(error), "requests": client.requests}))
            parser.exit(1)
        return
    if args.command in ["renew-access", "enroll-fomo-session"]:
        client = SocialClient("fomo", ".cache/fomo", max_requests=1, headers=credentials("fomo", args.key_file))
        try:
            manager = FomoSession(args.key_file)
            if args.command == "enroll-fomo-session":
                bootstrap = Path(args.bootstrap)
                if bootstrap.is_symlink() or bootstrap.stat().st_mode & 0o077:
                    parser.exit(1, "Bootstrap must be an owner-only regular file.\n")
                result = manager.enroll(json.loads(bootstrap.read_text()), client.headers, client._reserve_request)
                if bootstrap.resolve() == (Path(args.key_file).parent / ".cache/credentials/fomo-renewal-bootstrap.json").resolve():
                    bootstrap.unlink()
            else:
                result = manager.renew(client.headers, client._reserve_request)
            print(json.dumps({**result, "requests": client.requests, "transport": "http"}))
        except AccessRequired as error:
            print(json.dumps({"status": "authentication-required", "access": error.public(), "requests": client.requests}))
            parser.exit(1)
        except RetryLater as error:
            print(json.dumps({"status": "rate-limited", "retry": error.public(), "requests": client.requests}))
            parser.exit(1)
        return
    if args.command.startswith("collect-"):
        platform = args.command.removeprefix("collect-")
        transport = None
        try:
            if args.browser:
                from .browser_transport import BrowserTransport
                transport = BrowserTransport(args.bridge_port)
                print("Collector waiting at " + transport.origin, flush=True)
            session = FomoSession(args.key_file) if platform == "fomo" and not transport else None
            client = SocialClient(platform, args.cache, args.max_requests, args.refresh,
                                  credentials(platform, args.key_file), transport, session=session)
            result = (collect_fomo(client, args.handle, args.max_pages, args.detail_count, not args.no_graph, args.trade_id)
                      if platform == "fomo" else collect_pump(client, args.user_id, args.max_pages, args.tailer_calls))
            published_identity = result["profile"]["userHandle"] if platform == "fomo" else result["profileId"]
            output = args.output or str(Path("outputs/social") / platform / (published_identity + ".json"))
            artwork = None
            editorial = None
            if platform == "fomo":
                from .fomo_wrap import build_fomo_wrap
                from .artwork import cache_fomo_artwork
                model = build_fomo_wrap(result, include_candidates=True)
                project = Path(__file__).resolve().parents[1]
                artwork = cache_fomo_artwork(result, model, project / "web")
                if not args.no_editorial:
                    from .editorial import curate_if_configured
                    editorial = curate_if_configured(model, project, args.key_file)
            atomic_json(output, result)
            print(json.dumps({"output": output, "platform": platform, "coverage": result["coverage"],
                              "ingestion": result["ingestion"], "artwork": artwork, "editorial": editorial}), flush=True)
        except (FetchError, ValueError) as error:
            parser.exit(1, str(error) + "\n")
        finally:
            if transport:
                transport.close()
        return
    if args.command=="fetch":
        client=CoinGecko(key_from_file(args.key_file),args.cache,args.max_requests,refresh=args.refresh)
        result=fetch_dataset(client,args.wallet,args.from_date,args.to,timezone=args.timezone,max_pages=args.max_pages)
    elif args.command=="enrich":
        client=CoinGecko(key_from_file(args.key_file),args.cache,args.max_requests)
        result=enrich(client,json.loads(Path(args.dataset).read_text()),args.max_assets)
    else:
        data=json.loads(Path(args.dataset).read_text());participants=[]
        if args.participants:
            config=Path(args.participants)
            for p in json.loads(config.read_text()):
                participants.append({**p,"report":json.loads((config.parent/p["report_path"]).read_text())})
        result=analyze(data,participants)
    target=Path(args.output);target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(json_safe(result),indent=2)+"\n")
    if args.command=="analyze":
        print(json.dumps({"output":str(target),"swap_transactions":result["metrics"]["swap_transactions"],
                          "eligible_cards":[c["number"] for c in result["cards"] if c["eligible"]],
                          "supported_disposals":result["ledger"]["supported_disposals"],
                          "unknown_basis_disposals":result["ledger"]["unknown_basis_disposals"]}))
    else:print(json.dumps({"output":str(target),"requests":client.requests,"cache_hits":client.hits}))


if __name__=="__main__":main()
