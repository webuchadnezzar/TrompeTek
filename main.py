"""TrompeTek: entry point.

Copyright (C) 2026 Webuchadnezzar

This program is free software: you can redistribute it and/or modify it under the terms of
the GNU General Public License version 3 as published by the Free Software Foundation.
It is distributed WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
or FITNESS FOR A PARTICULAR PURPOSE. See the LICENSE file or <https://www.gnu.org/licenses/>.

python main.py                  play
python main.py --selftest       drive every failure scenario through the UI and quit
python main.py --selftest --shots DIR   ...and save a screenshot of each
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    selftest = "--selftest" in sys.argv
    shots = None
    if selftest and "--shots" in sys.argv:
        i = sys.argv.index("--shots") + 1
        if i >= len(sys.argv) or sys.argv[i].startswith("-"):
            sys.exit("usage: main.py --selftest --shots DIR")
        shots = sys.argv[i]
        os.makedirs(shots, exist_ok=True)

    import tkinter as tk
    from ui.app import App

    root = tk.Tk()
    app = App(root)
    if selftest:
        from ui.selftest import schedule
        schedule(app, shots)
    root.mainloop()
    if selftest and app.errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
