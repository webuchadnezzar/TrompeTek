# Contributing

Ideas, bug reports and pull requests are welcome from anyone.

## How changes get in

- Open an [issue](https://github.com/webuchadnezzar/TrompeTek/issues) for a bug or an idea,
  or fork the repository and open a pull request against `main`.
- Only the maintainer merges. `main` is protected: every change goes through a pull request,
  and nobody can push to it directly or rewrite its history.
- There is no automated CI. Run the checks yourself before opening a pull request and paste
  the results into its description:

  ```bash
  ./build.sh                                  # makes .venv, runs the tests, builds the app
  .venv/bin/python -m pytest -q               # physics tests (all must pass)
  .venv/bin/python main.py --selftest         # drives the real window: must print "UI errors: 0"
  ```

If you change the UI, also open the browser version locally (`python3 -m http.server 8000`, then
http://localhost:8000/web/?selftest) and check the console says `UI errors: 0`. The UI may use
only the parts of tkinter that `web/py/tkinter` provides; `tests/test_web.py` runs the self-test
through it.

## Guidelines

- Keep the game on the Python standard library: no runtime dependencies.
- The model is SI inside. Every input's range lives in `INPUT_SPECS` (`physics/model.py`) and
  every assumption in `physics/assumptions.py`; don't define a range anywhere else.
- If you change the physics, add or update a test, and say in the pull request how the
  numbers moved (the Trompe Library comparison in `KNOWN_ISSUES.md` is a good check).
- `FAILURES.md` is generated: after changing a failure mode run
  `.venv/bin/python -m physics --failures > FAILURES.md` (a test fails if it is stale).
- See "Adding a failure mode" in the README for the four places a new failure touches.

## Licence of contributions

TrompeTek is under the [GNU General Public License v3.0](LICENSE). By opening a pull request
you agree that your contribution is released under the same licence.
