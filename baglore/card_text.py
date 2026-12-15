"""Exact card wording from the production renderer; paragraph wrapping is omitted."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


def renderer_version():
    return hashlib.sha256(b''.join((ROOT / p).read_bytes() for p in
        ('web/cards.js', 'web/finale.js', 'web/edition-title.js', 'web/fomo-cards.js', 'web/card-copy.js',
         'web/scrapbook.js', 'web/scrapbook-pages.js', 'web/scrapbook-activity.js',
         'web/scrapbook-trades.js', 'web/scrapbook-history.js', 'scripts/card_text.mjs'))).hexdigest()


@lru_cache(maxsize=64)
def _snapshot(payload, version):
    try:
        result = subprocess.run(['node', str(ROOT / 'scripts/card_text.mjs')], input=payload.encode(),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, cwd=ROOT)
        if result.returncode or len(result.stdout) > 4_000_000:
            raise ValueError('Card text renderer failed')
        snapshots = {}
        for row in json.loads(result.stdout):
            svg = ElementTree.fromstring(row['svg'])
            nodes = [n for n in svg.iter('{http://www.w3.org/2000/svg}text') if n.get('data-copy-skip') != 'true']
            snapshots[row['id']] = {
                'headline': [''.join(n.itertext()) for n in nodes if n.get('data-motion') == 'headline'],
                'text': [''.join(n.itertext()) for n in nodes],
            }
        return snapshots
    except (OSError, subprocess.TimeoutExpired, ValueError, ElementTree.ParseError):
        raise ValueError('Card wording could not be read from the production renderer; existing decisions were preserved') from None


def snapshot(model):
    # Exclude artwork so image-cache binding cannot change semantic text or cache keys.
    def strip(v):
        if isinstance(v, dict): return {k: strip(x) for k,x in v.items() if k not in ('logoUrl','avatarUrl','editorial')}
        if isinstance(v, list): return [strip(x) for x in v]
        return v
    return _snapshot(json.dumps(strip(model), sort_keys=True, ensure_ascii=False), renderer_version())
