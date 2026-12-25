#!/bin/sh
# Build one self-contained file, dist/ldoc. It starts with a tiny shell header that
# picks python3 (or python2 on Red Hat / CentOS 6 and 7), followed by the zipped program.
set -eu
cd "$(dirname "$0")/.."
rm -rf build dist
mkdir -p build/app dist
cp -r linuxdoctor build/app/
find build/app -name '__pycache__' -prune -exec rm -rf {} +
find build/app -name '*.pyc' -delete
cat > build/app/__main__.py <<'PY'
import sys
from linuxdoctor.cli import run
sys.exit(run())
PY
(cd build/app && python3 - <<'PY'
import os, zipfile
with zipfile.ZipFile("../ldoc.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk("."):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, "."))
PY
)
cat > dist/ldoc <<'SH'
#!/bin/sh
for py in python3 /usr/libexec/platform-python python2 python; do command -v "$py" >/dev/null 2>&1 && exec "$py" "$0" "$@"; done
echo "Linux Doctor needs Python (python3, or python2 on old systems)." >&2; exit 1
SH
cat build/ldoc.zip >> dist/ldoc
chmod +x dist/ldoc
rm -rf build
echo "Built dist/ldoc ($(du -h dist/ldoc | cut -f1))"
