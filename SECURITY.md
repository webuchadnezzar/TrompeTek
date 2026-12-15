# Security

**TrompeTek is a vibe-coded hobby project with no security guarantee.**

- Most of the code was written by an AI coding assistant (Claude) under human direction.
  It has not been audited or had a security review.
- The macOS app is not signed or notarized by Apple. Download it only from this repository's
  [Releases](https://github.com/webuchadnezzar/TrompeTek/releases) page (each release lists the
  zip's SHA-256 checksum), or build it yourself from source with `./build.sh`.
- It is provided "as is", without warranty of any kind (see sections 15 and 16 of the
  [LICENSE](LICENSE)). You use it at your own risk.

## What it does on your machine

- It is an offline game. It makes no network connections. (The bundled Python includes its
  standard networking modules, but TrompeTek never uses them.)
- It reads and writes files only in `~/Library/Application Support/TrompeTek/`: the quicksave
  (`quicksave.json`) and an error log (`errors.log`).
- Once, on first launch, it renames a folder left by its pre-release name,
  `~/Library/Application Support/Trompe Builder/`, to the folder above, if that exists.
- Save files are plain JSON. Loading one never runs code from it; values that aren't valid
  numbers are replaced by defaults and everything is clamped to its valid range.
- Developer options only, when run from source: `python main.py --selftest` writes and deletes a
  temporary save (`_selftest.json`) in the folder above, and `--selftest --shots DIR` also
  saves screenshots of the game window into `DIR` with macOS's `screencapture` tool.

## The browser version

- It runs entirely in your browser tab: there is no server-side code, no account, no cookies and
  no analytics. Nothing you do is sent anywhere, and nothing is stored: refreshing the page
  starts over.
- The page is served by GitHub Pages. Python for the browser (Pyodide, a pinned version) is
  downloaded from the jsDelivr CDN (`cdn.jsdelivr.net`), so those two services see the
  requests your browser makes to them, as for any website.
- Other sites can host the same files (see [HOSTING.md](HOSTING.md)); there, that site's host
  sees the requests instead of GitHub Pages. A site can also host Pyodide itself, so the browser
  makes no requests to jsDelivr.

## Reporting a problem

Please report security problems privately through
[GitHub's private vulnerability reporting](https://github.com/webuchadnezzar/TrompeTek/security/advisories/new)
(the repository's **Security** tab → **Report a vulnerability**). Other bugs can go in a
public [issue](https://github.com/webuchadnezzar/TrompeTek/issues). There is no promised
response time.
