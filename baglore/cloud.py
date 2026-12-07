"""Container entrypoint: restore private state before starting the HTTP runtime."""
from pathlib import Path
import os
import sys


def check_access(root):
    import json
    from .storage import configure
    from .access import credentials
    from .social import SocialClient
    from .fomo_session import FomoSession
    from .ingest import CoinGecko, coingecko_key
    configure(root)
    results = []
    for platform in ('pump', 'fomo', 'coingecko'):
        try:
            if platform == 'coingecko':
                client = CoinGecko(coingecko_key(root/'.env.local'), root/'.cache/coingecko', 1, refresh=True)
                client.get('/ping')
            else:
                client = SocialClient(platform, root/'.cache'/platform, 3, refresh=True,
                                      headers=credentials(platform, root/'.env.local'),
                                      session=FomoSession(root/'.env.local') if platform == 'fomo' else None)
                path = '/users/936ac682-5d62-4d1d-a749-1caeabe05860' if platform == 'pump' else '/v2/users/userHandle/frankdegods'
                client.get(path)
            results.append({'platform':platform, 'status':'verified', 'requests':client.requests})
        except Exception as error:
            results.append({'platform':platform, 'status':'failed', 'errorType':type(error).__name__,
                            'httpStatus':getattr(error,'http_status',None)})
    print(json.dumps({'checks':results}),flush=True)


def main():
    os.umask(0o077)
    root = Path(__file__).resolve().parents[1]
    if sys.argv[1:] == ['--check-access']:
        check_access(root)
        return
    if os.environ.get('BAGLORE_DURABLE_STORAGE') == '1':
        from .storage import configure
        restored = configure(root).restore()
        print(f'Cloud state restored: {restored} files', flush=True)
    from .ui import main as serve
    sys.argv = [sys.argv[0], '--host', '0.0.0.0', '--port', '8080']
    serve()


if __name__ == '__main__':
    main()
