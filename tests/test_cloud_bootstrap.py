"""Exercise the real bootstrap manifest with fake credentials and no cloud calls."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('cloud_bootstrap',ROOT/'deploy/cloudflare/bootstrap.py')
bootstrap=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


class CloudBootstrapTests(unittest.TestCase):
    def test_actual_upload_calls_exclude_env_files_and_static_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            values={'COINGECKO_API_KEY':'cg-test-secret','PERPLEXITY_API_KEY':'perplexity-test-secret',
                    'PUMP_COOKIE':'pump-bootstrap-test-secret','FOMO_COOKIE':'fomo-bootstrap-test-secret',
                    'PUMP_USER_AGENT':'test-agent','FOMO_USER_AGENT':'test-agent'}
            (root/'.env.local').write_text(''.join(k+'='+v+'\n' for k,v in values.items()))
            folder=root/'.cache/credentials'
            folder.mkdir(parents=True)
            (folder/'fomo-session.json').write_text('{"cookies":[{"value":"rotating-session-test"}]}')
            (folder/'pump-request-headers.json').write_text(json.dumps({'headers':{
                'cookie':values['PUMP_COOKIE'],'authorization':'Bearer must-not-upload','accept':'application/json'},
                'headerOrder':['accept','cookie']}))
            uploaded={}
            def run(args):
                if args[:3]==['r2','buckets','list']:return '{"buckets":[]}'
                if args[:3]==['r2','buckets','create']:return '{}'
                if args[:3]==['r2','objects','put']:
                    path=Path(args[args.index('--file')+1])
                    self.assertFalse(path.name.startswith('.env'))
                    self.assertNotIn('.env',args[3])
                    uploaded[args[3]]=path.read_text()
                    return '{}'
                self.fail('Unexpected cloud command')
            with patch.object(bootstrap,'ROOT',root),patch.object(bootstrap,'run',side_effect=run), \
                    patch('sys.argv',['bootstrap.py','--initial']),contextlib.redirect_stdout(io.StringIO()):
                bootstrap.main()
            self.assertEqual(len(uploaded),2)
            payload=''.join(uploaded.values())
            for key in ('COINGECKO_API_KEY','PERPLEXITY_API_KEY','PUMP_COOKIE','FOMO_COOKIE'):
                self.assertNotIn(values[key],payload)
            self.assertNotIn('must-not-upload',payload)
            secrets_file=root/'.cache/cloudflare/worker-secrets.json'
            saved=json.loads(secrets_file.read_text())
            self.assertEqual({k:saved[k] for k in values},values)
            self.assertEqual(secrets_file.stat().st_mode & 0o777,0o600)
            profile=json.loads(uploaded['state/v1/.cache/credentials/pump-request-headers.json'])
            self.assertEqual(profile['headerOrder'],['accept','cookie'])
            self.assertEqual(profile['headers'],{'accept':'application/json'})


if __name__=='__main__':unittest.main()
