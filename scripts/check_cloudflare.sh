#!/bin/sh
# Checks that work from a clean checkout, without private snapshots or API keys.
set -eu
cd "$(dirname "$0")/.."

python3 -m compileall -q baglore
python3 -m unittest discover -s tests -p 'test_cloud_*.py'
for source in web/*.js scripts/*.mjs; do
  node --check "$source"
done
npm --prefix deploy/cloudflare run check
npm --prefix deploy/cloudflare test
