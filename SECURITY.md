# Security

**TrompeTek is a vibe-coded hobby project with no security guarantee.**

- Most of the code was written by an AI coding assistant (Claude) under human direction.
  It has not been audited or had a security review.
- The macOS app is not signed or notarized by Apple. Download it only from this repository's
  [Releases](https://github.com/webuchadnezzar/TrompeTek/releases) page, or build it yourself
  from source with `./build.sh`.
- It is provided "as is", without warranty of any kind (see sections 15 and 16 of the
  [LICENSE](LICENSE)). You use it at your own risk.

What it does on your machine: it is an offline game. It makes no network connections and
reads or writes files only in `~/Library/Application Support/TrompeTek/` (saves and an error
log).

## Reporting a problem

If you find a security issue, please open an issue at
https://github.com/webuchadnezzar/TrompeTek/issues, or use GitHub's private vulnerability
reporting from the repository's Security tab. There is no promised response time.
