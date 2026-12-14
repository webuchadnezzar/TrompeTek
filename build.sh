#!/bin/bash
# Build "TrompeTek.app" (universal: Apple Silicon + Intel) and dist/TrompeTek-macOS.zip.
# Needs python.org Python 3.13 (it ships Tk 8.6 and is universal2).
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-/Library/Frameworks/Python.framework/Versions/3.13/bin/python3}"
[ -x "$PY" ] || { echo "python.org Python 3.13 not found (https://www.python.org/downloads/macos/); or set PYTHON=/path/to/python3"; exit 1; }

if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
.venv/bin/pip install -q -r requirements-dev.txt

echo "== tests"
.venv/bin/python -m pytest -q

echo "== failure catalog -> FAILURES.md"
.venv/bin/python -m physics --failures > FAILURES.md

echo "== app"
VERSION=$(.venv/bin/python -c "import re;print(re.search(r'^VERSION = \"(.+)\"', open('ui/app.py').read(), re.M).group(1))")
.venv/bin/pyinstaller --noconfirm --clean --windowed --log-level WARN \
  --name "TrompeTek" \
  --osx-bundle-identifier io.github.webuchadnezzar.trompetek \
  --target-arch universal2 \
  main.py
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" dist/TrompeTek.app/Contents/Info.plist
codesign --force --deep --sign - dist/TrompeTek.app     # re-sign (ad hoc) after the plist edit
codesign --verify --deep --strict dist/TrompeTek.app

echo "== zip"
rm -f dist/TrompeTek-macOS.zip
ditto -c -k --sequesterRsrc --keepParent dist/TrompeTek.app dist/TrompeTek-macOS.zip

echo "Built: $(pwd)/dist/TrompeTek.app  (v$VERSION)"
echo "       $(pwd)/dist/TrompeTek-macOS.zip"
echo "First launch: it is unsigned; see README (Install)."
