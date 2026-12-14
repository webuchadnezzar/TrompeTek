# Changelog

## Unreleased

- **Play in the browser** at https://webuchadnezzar.github.io/TrompeTek/. The game's own
  Python runs in the page (Pyodide); a small stand-in for tkinter draws the same screen. A
  loading page shows the download's progress. Refreshing starts a new game; nothing is kept.

## 0.7.1

- A damaged or hand-edited save no longer breaks the app. Values that aren't numbers take
  their defaults, everything is clamped to its valid range (the model's assumptions too), and
  a save that can't be read at all is refused with a message, leaving your design as it was.
- Saving is crash-safe: the file is written aside and then swapped in.
- The status board (running state, time speed, game clock, MWh) moved to the top of the right
  panel.
- The app now includes the licences of everything it bundles (`THIRD_PARTY_NOTICES.md`).
- Releases include a SHA-256 checksum of the zip.
- Pinned build tools; the version is set consistently in the app.

## 0.7.0

First public release: macOS app (Apple Silicon and Intel), model 0.7 (self-inducting intake,
mixing-head loss, detrainment, calibrated dissolution), Trompe Library of four historical
plants, GPL-3.0.
