#!/bin/sh
# Build one self-contained file, dist/ldoc, that runs on any Linux with Python 3.6+.
set -eu
cd "$(dirname "$0")/.."
rm -rf build dist
mkdir -p build/app dist
cp -r linuxdoctor build/app/
find build/app -name '__pycache__' -prune -exec rm -rf {} +
python3 -m zipapp build/app -p '/usr/bin/env python3' -m 'linuxdoctor.cli:run' -c -o dist/ldoc
chmod +x dist/ldoc
rm -rf build
echo "Built dist/ldoc ($(du -h dist/ldoc | cut -f1))"
