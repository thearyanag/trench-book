"""One-time private Cloudflare bootstrap; never refresh this from stale local state."""
import concurrent.futures
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from baglore.access import env_values
from baglore.storage import allowed as durable_file_allowed


def run(args):
    result = subprocess.run(['cf', *args], capture_output=True, text=True, cwd=ROOT, timeout=90)
    if result.returncode:
        # CLI errors can contain request details. Keep them private and fail closed.
        raise RuntimeError('Cloudflare provisioning request failed: ' + ' '.join(args[:3]))
    return result.stdout


def private_json(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(value, stream)
        stream.write('\n')


def main():
    if sys.argv[1:] not in (['--initial'], ['--plan']):
        raise SystemExit('Use --plan to review, or --initial for the first deployment into a new bucket.')
    plan_only = sys.argv[1:] == ['--plan']
    folder = ROOT/'.cache/cloudflare'
    if not plan_only and (folder/'bootstrap.json').exists():
        raise SystemExit('Already bootstrapped. Preserve the remote rotating session.')
    permitted = {'COINGECKO_API_KEY', 'PERPLEXITY_API_KEY', 'PUMP_COOKIE',
                 'PUMP_USER_AGENT', 'FOMO_COOKIE', 'FOMO_USER_AGENT'}
    values = {k: v for k, v in env_values(ROOT/'.env.local').items() if k in permitted and v}
    required = [ROOT/'.cache/credentials/fomo-session.json', ROOT/'.cache/credentials/pump-request-headers.json']
    if not permitted <= values.keys() or not all(p.is_file() for p in required):
        raise SystemExit('Existing provider enrollment is incomplete; nothing uploaded.')
    if any(len((k+v).encode())>16000 for k,v in values.items()):
        raise SystemExit('A provider secret exceeds the container environment limit.')
    seed = list(required)
    for path in (ROOT/'.cache/wraps').glob('*.json'):
        seed.append(path)
        seed.extend((ROOT/'.cache/editorial'/path.stem).glob('*.json'))
    if plan_only:
        print(json.dumps({'bucket':'baglore-state','access':'private',
                          'workerSecrets':sorted(values)+['PREVIEW_PASSWORD'],
                          'objects':['state/v1/'+p.relative_to(ROOT).as_posix() for p in seed],
                          'pumpHeaderCredentialsRemoved':True},indent=2))
        return
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    inventory=json.loads(run(['r2','buckets','list','--name-contains','baglore-state','--per-page','100']))
    if not isinstance(inventory,dict) or not isinstance(inventory.get('buckets'),list):
        raise SystemExit('Could not verify that the destination is a new bucket.')
    if any(bucket.get('name')=='baglore-state' for bucket in inventory['buckets']):
        raise SystemExit('Destination bucket already exists. Inspect remote state before any re-enrollment.')
    run(['r2', 'buckets', 'create', '--name', 'baglore-state', '--location-hint', 'apac'])
    secret_file = folder/'worker-secrets.json'
    if not secret_file.exists():
        private_json(secret_file, {**values,'PREVIEW_PASSWORD':secrets.token_urlsafe(32)})
    if not permitted <= json.loads(secret_file.read_text()).keys():
        raise SystemExit('The prepared Worker secrets file is incomplete; review it before deploying.')
    password = json.loads(secret_file.read_text())['PREVIEW_PASSWORD']
    access = folder/'preview-access.txt'
    if not access.exists():
        fd = os.open(access, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            stream.write('Username: baglore\nPassword: ' + password + '\n')
    with tempfile.TemporaryDirectory(prefix='baglore-bootstrap-') as temp:
        profile=json.loads(required[1].read_text())
        profile['headers']={k:v for k,v in profile['headers'].items() if k.lower() not in ('cookie','authorization','proxy-authorization','x-api-key')}
        sanitized=Path(temp)/'pump-request-headers.json'
        private_json(sanitized,profile)
        pairs=[(sanitized if p==required[1] else p,p.relative_to(ROOT).as_posix()) for p in seed]
        if any(not durable_file_allowed(key) for _,key in pairs):
            raise RuntimeError('Refusing an unsupported R2 payload; environment files must use Worker secrets.')
        def upload(pair):
            path, key = pair
            run(['r2', 'objects', 'put', 'state/v1/'+key, '--bucket-name', 'baglore-state', '--file', str(path)])
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(upload, pairs))
    private_json(folder/'bootstrap.json', {'bucket': 'baglore-state', 'files': len(pairs), 'providerKeys': sorted(values)})
    print(json.dumps({'status': 'bootstrapped', 'privateFiles': len(pairs), 'previewCredentialsFile': str(access)}))


if __name__ == '__main__':
    main()
