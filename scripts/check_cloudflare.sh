#!/bin/sh
# Checks that work from a clean checkout, without private snapshots or API keys.
set -eu
cd "$(dirname "$0")/.."

python3 -m compileall -q baglore
python3 -m unittest discover -s tests -p 'test_cloud_*.py'
python3 -m unittest discover -s tests -p 'test_user_flow.py'
python3 -m unittest discover -s tests -p 'test_ingest.py'
python3 -m unittest discover -s tests -p 'test_concurrency.py'
python3 -m unittest discover -s tests -p 'test_load_capacity.py'
python3 -m unittest discover -s tests -p 'test_fallback.py'
python3 -m unittest discover -s tests -p 'test_history_cards.py'
python3 -m unittest discover -s tests -p 'test_video.py' -k VideoRuntimeTests
node --test tests/journey.test.mjs tests/video-timing.test.mjs tests/share-x.test.mjs
for source in web/*.js scripts/*.mjs scripts/video/*.mjs; do
  node --check "$source"
done
npm --prefix deploy/cloudflare run check
npm --prefix deploy/cloudflare test
