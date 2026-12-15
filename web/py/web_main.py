"""Start TrompeTek in the browser (Pyodide). web/boot.js writes the game's files next to this one.

Everything lives in this page only: reloading starts a new game, and nothing is kept.
"""


def start(selftest=False):
    import tkinter as tk          # the stand-in in web/py/tkinter
    from ui.app import App

    root = tk.Tk()
    app = App(root)
    if selftest:
        from ui.selftest import schedule
        schedule(app, None)
    return app
