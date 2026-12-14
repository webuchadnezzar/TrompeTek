"""TrompeTek: entry point.

python main.py                  play
python main.py --selftest       drive every failure scenario through the UI and quit
python main.py --selftest --shots DIR   ...and save a screenshot of each
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    import tkinter as tk
    from ui.app import App

    root = tk.Tk()
    app = App(root)
    if "--selftest" in sys.argv:
        from ui.selftest import schedule
        shots = None
        if "--shots" in sys.argv:
            shots = sys.argv[sys.argv.index("--shots") + 1]
            os.makedirs(shots, exist_ok=True)
        schedule(app, shots)
    root.mainloop()
    if "--selftest" in sys.argv and app.errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
