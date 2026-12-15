#!/bin/bash
# Build "TrompeTek.app" (universal: Apple Silicon + Intel) and dist/TrompeTek-macOS.zip,
# and the browser version's bundle dist/TrompeTek-web-vX.Y.Z.zip (build_web.py).
# Needs python.org Python 3.13 (it ships Tk 8.6 and is universal2).
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-/Library/Frameworks/Python.framework/Versions/3.13/bin/python3}"
[ -x "$PY" ] || { echo "python.org Python 3.13 not found (https://www.python.org/downloads/macos/); or set PYTHON=/path/to/python3"; exit 1; }
PYFW="$("$PY" -c 'import sys; print(sys.base_prefix)')"     # .../Python.framework/Versions/3.13

if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi
.venv/bin/pip install -q -r requirements-dev.txt

echo "== tests"
.venv/bin/python -m pytest -q          # includes a check that FAILURES.md is current

echo "== app"
VERSION=$(.venv/bin/python -c "import re;print(re.search(r'^VERSION = \"(.+)\"', open('ui/app.py').read(), re.M).group(1))")
.venv/bin/pyinstaller --noconfirm --clean --windowed --log-level WARN \
  --name "TrompeTek" \
  --osx-bundle-identifier io.github.webuchadnezzar.trompetek \
  --target-arch universal2 \
  main.py
APP=dist/TrompeTek.app
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Delete :CFBundleVersion" "$APP/Contents/Info.plist" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $VERSION" "$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Delete :NSHumanReadableCopyright" "$APP/Contents/Info.plist" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Add :NSHumanReadableCopyright string Copyright (C) 2026 Webuchadnezzar. GPL-3.0." "$APP/Contents/Info.plist"

# licences: TrompeTek's own, and those of what PyInstaller bundles (see THIRD_PARTY_NOTICES.md)
LIC="$APP/Contents/Resources/licenses"
mkdir -p "$LIC"
cp LICENSE THIRD_PARTY_NOTICES.md "$LIC/"
cp "$PYFW/Resources/English.lproj/Documentation/_sources/license.rst.txt" "$LIC/Python-and-bundled-libraries.txt"
cp "$PYFW/Frameworks/Tcl.framework/Versions/8.6/Resources/license.terms" "$LIC/Tcl.txt"
cp "$PYFW/Frameworks/Tk.framework/Versions/8.6/Resources/license.terms" "$LIC/Tk.txt"
cp .venv/lib/python3.13/site-packages/pyinstaller-*.dist-info/licenses/COPYING.txt "$LIC/PyInstaller.txt"

codesign --force --deep --sign - "$APP"     # re-sign (ad hoc) after editing the bundle
codesign --verify --deep --strict "$APP"

echo "== zip"
ZIP=dist/TrompeTek-macOS.zip
rm -f "$ZIP" "$ZIP.sha256"
ditto -c -k --sequesterRsrc --keepParent "$APP" "$ZIP"
(cd dist && shasum -a 256 TrompeTek-macOS.zip > TrompeTek-macOS.zip.sha256)

echo "== web bundle"
.venv/bin/python build_web.py

echo "Built: $(pwd)/$APP  (v$VERSION)"
echo "       $(pwd)/$ZIP"
echo "SHA-256: $(cut -d' ' -f1 "$ZIP.sha256")   (put this in the release notes)"
echo "Web:     $(pwd)/dist/TrompeTek-web-v$VERSION.zip"
echo "SHA-256: $(cut -d' ' -f1 "dist/TrompeTek-web-v$VERSION.zip.sha256")   (this one too)"
echo "First launch: it is unsigned; see README (Install)."
