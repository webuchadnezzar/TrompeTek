# Hosting TrompeTek on your own website

The browser version is a folder of static files. Any web host that can serve files can run it:
no server code, database or build step. The game runs entirely in each visitor's browser and
keeps nothing (refreshing starts a new game).

## 1. Get the bundle

Each [release](https://github.com/webuchadnezzar/TrompeTek/releases) has
`TrompeTek-web-vX.Y.Z.zip` (about 100 KB) and its `.sha256` checksum. It unzips to one folder:

```
trompetek/
  index.html            the loading page and the game (open this)
  boot.js, tk.js, ...   the page's scripts and style
  py/                   the game's Python, and a small stand-in for tkinter
  VERSION               which release this is
  HOSTING.md, LICENSE, THIRD_PARTY_NOTICES.md
```

Put that folder anywhere on your site, for example at `https://example.com/trompetek/`. All
of its links are relative, so it works at any address. Don't rename or move what's inside it.

To build the bundle from source instead: `python3 build_web.py` (writes
`dist/TrompeTek-web-vX.Y.Z.zip`, plus an unzipped copy in `dist/web/`).

## 2. Pull it into your website's repository

Pin a version in your site's repository and fetch it with a small script, so updating is a
one-line change. Save this as, say, `scripts/fetch-trompetek.sh`, then set `VERSION` and
`SHA256` from the release notes and `DEST` to the folder your site publishes:

```bash
#!/bin/sh
# Fetch TrompeTek's browser version into $DEST, checked against its published SHA-256.
set -eu
VERSION=0.8.0
SHA256=paste-the-sha256-from-the-release-notes
DEST=public/trompetek

URL="https://github.com/webuchadnezzar/TrompeTek/releases/download/v$VERSION/TrompeTek-web-v$VERSION.zip"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "$URL" -o "$tmp/bundle.zip"
if command -v sha256sum >/dev/null; then
  echo "$SHA256  $tmp/bundle.zip" | sha256sum -c -
else
  echo "$SHA256  $tmp/bundle.zip" | shasum -a 256 -c -
fi
unzip -q "$tmp/bundle.zip" -d "$tmp"
rm -rf "$DEST"
mkdir -p "$(dirname "$DEST")"
mv "$tmp/trompetek" "$DEST"
echo "TrompeTek $(cat "$DEST/VERSION") is in $DEST"
```

Then either:

- **commit the fetched folder** (simplest; your site deploys without reaching GitHub), or
- **run the script in your site's build** (for example before `npm run build`) and add `DEST`
  to `.gitignore`.

To update, change `VERSION` and `SHA256` and run the script again.

## 3. Link to it or put it in a page

Link to the folder (`/trompetek/`) to give the game a whole page, or embed it in one of your
pages:

```html
<iframe src="/trompetek/" title="TrompeTek" width="1400" height="950"
        style="border:0; max-width:100%"></iframe>
```

The game is about 1,380 × 930 px and shrinks to fit a smaller frame or window (it never
enlarges). It is a keyboard game: keys work as soon as it has loaded, and after a click inside
the frame if the visitor has clicked elsewhere on your page. It needs a keyboard to play well,
so it suits desktop visitors more than phones.

## What visitors' browsers download

| From | What | Size |
|---|---|---|
| your site | the bundle's files | about 300 KB, uncompressed |
| `cdn.jsdelivr.net` | [Pyodide](https://pyodide.org), Python compiled to WebAssembly | about 12 MB, first visit only (then cached) |

jsDelivr sees each visitor's IP address and browser, like any CDN. The game itself has no
analytics or cookies and stores nothing.

### Hosting Pyodide yourself (no third-party requests)

`python3 build_web.py --with-pyodide` builds `TrompeTek-web-vX.Y.Z-with-pyodide.zip`: the same
bundle plus Pyodide's five core files in `trompetek/pyodide/` (about 12 MB), with the page set
to load them from there. Your host should serve `.wasm` files as `application/wasm`; most do.
Pyodide is under the Mozilla Public License 2.0 (see `THIRD_PARTY_NOTICES.md`).

To do the same by hand, download `pyodide.js`, `pyodide.asm.mjs`, `pyodide.asm.wasm`,
`pyodide-lock.json` and `python_stdlib.zip` from
`https://cdn.jsdelivr.net/pyodide/v<version>/full/` (the version is `PYODIDE_VERSION` in
`boot.js`) into `trompetek/pyodide/`, and add `data-pyodide="pyodide/"` to the `boot.js`
`<script>` tag in `index.html`.

### Content-Security-Policy

If your site sends a CSP header, the game needs at least:

```
script-src 'self' https://cdn.jsdelivr.net 'wasm-unsafe-eval';
connect-src 'self' https://cdn.jsdelivr.net;
style-src 'self' 'unsafe-inline';
img-src 'self' data:
```

With Pyodide hosted yourself, drop `https://cdn.jsdelivr.net` from both lines. (Both were
checked in Chrome with the UI self-test.)

## Checking it works

Open `/trompetek/?selftest`: the game runs through every failure scenario, then quits. The
browser's developer console should end with `UI errors: 0`.

If the loading screen says *TrompeTek couldn't start*, the message under it says why. Usually
Pyodide couldn't be downloaded (a blocked CDN, a CSP missing the lines above) or a file of the
bundle is missing.

## Licence

TrompeTek is under the GNU GPL v3.0 (`LICENSE`). Hosting the bundle is distributing it: keep
`LICENSE` with it and keep the page's link to the source code. The bundle already contains the
game's complete Python source, so nothing else is needed. If you change the game, your changed
version must also be under the GPL v3.0, with its source available.
