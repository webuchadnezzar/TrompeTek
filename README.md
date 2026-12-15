# TrompeTek

A single-screen trompe simulator with a retro look. Change the trompe and the
physics re-solves at once (about 6 ms); the cross-section animates from the
results.

> **Vibe-coded, no guarantees.** TrompeTek was written largely by an AI coding assistant
> (Claude) under human direction. It has not had a security review, and the code is
> unsigned. It comes with **no warranty and no security guarantee** of any kind: use it at
> your own risk. The physics is an educational estimate, not an engineering tool; don't
> use it to design or rate real equipment. See [SECURITY.md](SECURITY.md).

## Play in your browser

**https://webuchadnezzar.github.io/TrompeTek/**: no install. The whole game runs in the page
(Python compiled to WebAssembly, via [Pyodide](https://pyodide.org)). The first visit downloads
about 12 MB, which the browser caches. Nothing is kept: refreshing starts a new trompe, and a
save (S) lasts only until you refresh. It works best with a keyboard, on a screen at least
about 1,250 px wide (it shrinks to fit smaller windows).

**On your own website:** each release has `TrompeTek-web-vX.Y.Z.zip`, a folder of static
files that any web host can serve, at any address or in an `<iframe>`. See
[HOSTING.md](HOSTING.md) for how to pull it into your site's repository, embed it, and host
Python for the browser yourself.

## Install (macOS)

1. Download **TrompeTek-macOS.zip** from the
   [latest release](https://github.com/webuchadnezzar/TrompeTek/releases/latest) and unzip it.
2. Drag **TrompeTek.app** into Applications.
3. The app is not signed by Apple, so the first launch is blocked. Open it once, click
   **Done**, then go to **System Settings → Privacy & Security**, scroll down and click
   **Open Anyway**. (Or, in Terminal: `xattr -dr com.apple.quarantine /Applications/TrompeTek.app`.)

To check your download, compare `shasum -a 256 TrompeTek-macOS.zip` with the SHA-256 in the
release notes. What changed in each version is in [CHANGELOG.md](CHANGELOG.md).

Runs on macOS 11 or later, Apple Silicon and Intel. Saves and the error log live in
`~/Library/Application Support/TrompeTek/`.

## Run from source

Needs [python.org Python 3.13](https://www.python.org/downloads/macos/) (it includes Tk 8.6;
Homebrew Python needs `brew install python-tk`). The game itself uses only the standard library.

```bash
git clone https://github.com/webuchadnezzar/TrompeTek.git && cd TrompeTek
python3.13 main.py                          # play

./build.sh                                  # venv, tests, dist/TrompeTek.app + zip, web bundle
python3 build_web.py                        # only the web bundle: dist/TrompeTek-web-vX.Y.Z.zip
.venv/bin/python -m physics                 # results table for the default trompe (--metric)
.venv/bin/python -m physics --failures      # failure catalog as Markdown
.venv/bin/python -m pytest -q               # physics tests
.venv/bin/python main.py --selftest         # drive every failure scenario through the UI
```

To try the browser version locally, serve the repository root and open `/web/`
(add `?selftest` to run the UI self-test in the page; the browser console prints `UI errors: 0`):

```bash
python3 -m http.server 8000      # then open http://localhost:8000/web/
```

## Keys

`H` show/hide this key list over the right panel · `↑ ↓` select · `← →` adjust (shift = ×10) · `1–9` jump to a row in the current section · `TAB` jump to the next section · `ENTER` open a tool (OTHER section) ·
`U` imperial/metric · `A` assumptions · `F` failure catalog · `Z` undo · `Y` (or shift-Z) redo ·
`S` save · `L` load · `[` `]` (or `,` `.`) slow down / speed up time · `I` identify (number badges
on the drawing for every row) · `D` failure dialogs on/off · `R` reset · `Q` `Q` quit (press twice).

**Time dilation:** ×0.25 to ×50. At ×1 the bubbles, falling jet and riser water move at their
real modelled speed on the drawing's scale, so a bubble takes the "bubble trip time" readout
to reach the chamber. The game starts at ×10. Decorative motion (air puffs, ripples, fizz)
scales too, but it isn't a measured speed.

**Right panel:** the TROMPETEK title and the status board (running state, time speed, elapsed game time, MWh produced) on top, then all five sections (main, generator, environment, advanced, other) are shown at once, with units and time pinned to the bottom. MAIN is what you design (pipes, chamber, diversion, demand). ENVIRONMENT is the site you find: altitude, weather (barometer ± from standard), air temperature and humidity, incoming water temperature, how saturated with gas the incoming water already is, and how much the river must keep. ADVANCED holds the model's tunable assumptions. The trompe is **self-inducting** (model 0.7): it draws whatever air balances the column, and *Air intake limit* in MAIN is only a valve; switch *Self-inducting intake* OFF in ADVANCED to feed a fixed ratio instead. OTHER holds tools: **Trompe Library** (ENTER or click) swaps the panel for a list of real hydraulic air compressors (Dynamic Earth 2017, Ainsworth 1898, Magog 1896, Ragged Chutes 1910), plus Pactola, a design study at Pactola Reservoir, 1,396 m up (the best split of 200 ft between fall and riser on 10 cfs). ↑↓ picks one and shows its record next to what the model makes of it (efficiency before and after air dissolves), then the design it loads, with each value marked `rec` (from a record) or `est` (a guess); ENTER or a click loads it (Z undoes), Esc goes back. Site data and the reasoning behind every estimate are in `physics/library.py`.

**River:** rows 3–4 set the river flow and the share diverted to the trompe (water supply = river × diversion). The drawing shows the bypass reach between intake and tailrace; it thins out, and turns into a dotted dry bed with a warning, when less than 10 % of the river is left there (adjustable in the environment section). Saves from before this change load with the same water supply.

**Air volumes:** *cfm* is free air (volume at your site's pressure, air temperature and humidity). *scfm* is the same dry air at 14.696 psia and 68 °F (CAGI/ASME). Switch the reference to 60 °F or 0 °C (normal) in the advanced section. Near sea level the two figures differ by a few percent; at altitude scfm is much lower.

**Power target (the goal):** you set how much electricity you want, in kW (kilowatts: energy per second, so 1 kW running for one game hour makes 1 kWh), as the last-but-two row on MAIN. The game works backwards: it finds the air the generator needs to make exactly that power after the air line's pressure loss and temperature change, and draws that much from the chamber. Extra air vents at the blow-off; if the trompe can't make enough, AIR_STARVED and the generator falls short. A line that is too narrow or long can't carry enough air for the target at all (past a point more air just loses more pressure): AIR_LINE_CHOKED, and the generator runs at the most the line allows.

**Air line and generator (estimate):** the air travels down the air line (GENERATOR section: length and diameter) to the generator, drawn at the right as a wedge with the line in, the exhaust line out and a power wire. On the way the air loses pressure to friction and fittings and drifts from the water temperature toward the air temperature (`physics/airline.py`; heat-transfer U, fittings loss and the expander, generator and electrical efficiencies are in the generator section too). The generator gets what's left at the end of the line: an ideal-gas isentropic expansion down to site atmosphere (`physics/generator.py`). The symbol shows power now and the target. The **board under the TROMPETEK title** (top of the right panel) shows the running state, the time speed, the **game clock** (game time elapsed, hours:minutes:seconds) and the **MWh produced** so far. Both counters run on game time (×1 = real time), are saved with S and are cleared by R, so MWh ÷ elapsed hours is the average power. Warnings: AIR_LINE_LOSS (over 10 % of the pressure lost), AIR_LINE_CHOKED and EXPANDER_FROST (exhaust below freezing and its dew point). It is an estimate, not a rating. Saves from before the power target load with the default 0.8 kW target.

**Air humidity:** the chamber air is always saturated at the water temperature, so its pressure dew point equals the water temperature whatever the intake humidity. Once expanded to atmosphere it is very dry (readouts: dew point in line / at 1 atm, RH, moisture removed). If the air line is colder than the water, the orange "Condensate in the Air Line" warning appears (ice below freezing).

**Colours:** only numbers you can change directly (your design, site and assumption settings) are **bold green**. Numbers the model works out (pressures, flows, power, temperatures, MWh) are **bold yellow**. The words with any value are yellow. Warnings are
orange and failures are red.

**Errors:** if anything goes wrong inside the app, it is written to
`~/Library/Application Support/TrompeTek/errors.log`.
`Enter`, `Esc` or `space` closes a failure dialog. Saves go to
`~/Library/Application Support/TrompeTek/quicksave.json`.
You can also click a row, or its ◀ ▶ arrows.

## Layout

| Path | What |
|---|---|
| `physics/solver.py` | The model: downcomer march, operating point, power budget, failure checks |
| `physics/assumptions.py` | **Every** assumption (the in-game `A` screen renders this list) |
| `physics/failures.py` | **Every** failure mode, with its cause, fix and animation description, plus ideas not yet modelled |
| `physics/airline.py` | Air line from chamber to generator: compressible pressure loss and heat exchange |
| `physics/generator.py` | Compressed air → electricity estimate (isentropic expander + generator), with its own input validation |
| `physics/properties.py` | Water, air and gas-solubility properties |
| `physics/units.py` | Imperial/metric display (the model is SI inside) |
| `physics/model.py` | Inputs, `INPUT_SPECS` (ranges and steps for every input), Results, `sanitize`, save format |
| `ui/scene.py` | Cross-section drawing; `FAILURE_FX` maps a failure id to its animation, `PRESENTATION` says how each is shown |
| `ui/app.py` | Window, game loop, undo/redo, save/load, menu, readouts, log, overlays and failure dialogs |
| `ui/controls.py` | On-screen rows, built from `INPUT_SPECS` and the adjustable assumptions |
| `ui/selftest.py` | Drives the real window through every scenario, plus undo, save/load and dialogs |
| `web/` | The browser version: loading page (`index.html`, `boot.js`), and a small stand-in for tkinter (`web/py/tkinter`) that draws the same UI in the page |
| `build_web.py` | Builds the browser version's release bundle (`dist/TrompeTek-web-vX.Y.Z.zip`) |
| `HOSTING.md` | How to host the browser version on your own website |
| `FAILURES.md` | Generated failure catalog |
| `KNOWN_ISSUES.md` | Known limits of the model and the app |
| `CHANGELOG.md` | What changed in each release |
| `CONTRIBUTING.md` | How to propose changes, and the checks to run first |
| `THIRD_PARTY_NOTICES.md` | Licences of what the macOS app bundles (Python, Tcl/Tk, PyInstaller) |

## Adding a failure mode

1. Add a `FailureMode` to `CATALOG_LIST` in `physics/failures.py`. If it isn't
   modelled yet, add it to `NOT_YET_MODELLED` instead.
2. Detect it in `solver.py` (`fails.append((ID, detail))`). Use `q(kind, value)`
   for numbers with units.
3. Say how it is shown in `PRESENTATION` in `ui/scene.py`. If it is animated, write
   an `_fx_<name>` function and register it in `FAILURE_FX`. A test fails if a
   catalog mode has no presentation.
4. Add a test in `tests/test_physics.py` and a scenario in `ui/selftest.py`.

## License

Copyright (C) 2026 Webuchadnezzar

TrompeTek is free software under the [GNU General Public License v3.0](LICENSE). You may
use, copy, modify and share it. If you publish or distribute a modified version, you must
release its full source code under the same license.

Not required by the license, but please send your improvements back: open a pull request
or an issue at https://github.com/webuchadnezzar/TrompeTek. See [CONTRIBUTING.md](CONTRIBUTING.md).
