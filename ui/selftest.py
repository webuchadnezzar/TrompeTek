"""Drive the real UI through every failure scenario, then quit.

python main.py --selftest [--shots DIR]   (exit code 1 if any UI callback raised)
"""
import copy
import math
import os
import subprocess
import sys

from physics import Inputs, default_params
from physics.units import FT, IN, CFS, CFM

SCENARIOS = [
    ("default", {}, {}),
    ("no_head", {"tail_height": 250 * FT}, {}),
    ("bubble_stall", {"downcomer_d": 30 * IN}, {}),
    ("air_bound", {"tail_height": 244 * FT}, {}),          # 1 ft fall can't pay the mixing-head loss
    ("choke_freefall", {"air_ratio": 1.5, "tail_height": 120 * FT}, {}),
    ("spillway_friction", {"river_flow": 20 * CFS, "diversion": 1.0, "downcomer_d": 4 * IN}, {}),
    ("carry_under", {"river_flow": 20 * CFS, "diversion": 1.0, "downcomer_d": 30 * IN, "riser_d": 30 * IN,
                     "chamber_d": 1 * FT, "chamber_len": 1 * FT}, {}),
    ("fizzy_ice", {"water_temp": 0.5, "air_ratio": 0.5}, {"k_L": 0.002}),
    ("mixing_head", {"tail_height": 235 * FT}, {}),
    ("starved", {"power_target": 5000.0}, {}),
    ("blow_off_warm", {"power_target": 30.0, "water_temp": 30}, {}),
    ("dry_river", {"river_flow": 1 * CFS, "diversion": 0.95}, {}),
    ("cold_line", {"air_temp": -8.0}, {}),
    ("air_line_loss", {"air_line_d": 0.5 * IN, "power_target": 600.0}, {}),
    ("air_line_choked", {"air_line_d": 0.25 * IN}, {}),
    ("warm_short_no_frost", {"tail_height": 5.0, "air_temp": 40.0}, {}),
    ("metric", {}, {}),
]


def schedule(app, shots=None):
    seen = set()
    state = {"i": 0}

    def step():
        i = state["i"]
        if i >= len(SCENARIOS):
            # exercise the menu and overlays once
            for k in ("assumptions", "failures"):
                app._show_overlay(k)
            app._hide_overlay()
            app.set_page("env"); app.adjust(0, +1); app.adjust(3, -1, True); app.adjust(5, +1)
            app.set_page("advanced"); app.adjust(0, +1); app.adjust(3, -1, True); app.set_page("main")
            app.adjust(0, +1); app.adjust(2, -1, True); app.adjust(8, +1)
            app.root.update()
            problems = _check_state_features(app)
            for p in problems:
                print("CHECK FAILED:", p)
            app.errors.extend(problems)
            print("failure modes seen:", sorted(seen))
            print("UI errors:", len(app.errors))
            app.root.destroy()
            return
        name, inp, prm = SCENARIOS[i]
        app.inputs = Inputs(**inp)
        app.params = {**default_params(), **prm}
        if name == "metric":
            app.system = "metric"
        app.recompute()
        seen.update(f for f, _ in app.res.failures)
        for p in _overflowing_lines(app):
            print("CHECK FAILED:", name, p)
            app.errors.append(p)
        state["i"] += 1

        def shot():
            if shots:
                app.root.update()
                x, y = app.root.winfo_rootx(), app.root.winfo_rooty()
                w, h = app.root.winfo_width(), app.root.winfo_height()
                path = os.path.join(shots, f"{i:02d}_{name}.png")
                r = subprocess.run(["screencapture", "-x", "-R", f"{x},{y},{w},{h}", path],
                                   capture_output=True, check=False)
                if r.returncode or not os.path.exists(path):
                    # no screen-recording permission: dump the scene canvas as SVG instead
                    from .svgdump import canvas_to_svg
                    from .app import CANVAS_W, CANVAS_H
                    with open(path[:-4] + ".svg", "w") as fh:
                        fh.write(canvas_to_svg(app.canvas, CANVAS_W, CANVAS_H))
            step()
        app.root.after(1500, shot)

    app.root.after(300, step)


def _overflowing_lines(app):
    """Lines too long for their box: Tk wraps them, which pushes the box's last line out of view."""
    problems = []
    for name in ("readouts", "board", "settings", "menu"):
        w = getattr(app, name)
        width = int(w.cget("width"))
        for line in w.get("1.0", "end-1c").split("\n"):
            if len(line) > width:
                problems.append(f"{name}: {len(line)} characters in a {width}-wide box: {line.strip()!r}")
    return problems


def _check_state_features(app):
    """Undo/redo, save/load round trip and the FAIL-dialog queue (audit additions)."""
    from . import app as app_mod
    problems = []
    app.dialogs_on = True
    app.dialog_queue.clear()
    app.commit(lambda: setattr(app, "inputs", Inputs()))
    start = copy.deepcopy(app.inputs)
    app.commit(lambda: setattr(app.inputs, "head_height", 300 * FT))
    app.undo()
    if app.inputs != start:
        problems.append("undo did not restore the previous design")
    app.redo()
    if app.inputs.head_height != 300 * FT:
        problems.append("redo did not re-apply the change")
    # entering a FAIL state (no head) must queue a dialog
    app.commit(lambda: setattr(app.inputs, "tail_height", 400 * FT))
    if app.overlay_kind != "dialog" or not app.dialog_queue:
        problems.append("FAIL state did not open a failure dialog")
    while app.dialog_queue:
        app._dismiss_dialog()
    if app.overlay_kind == "dialog":
        problems.append("dialog did not close after dismissing the queue")
    # the generator's MWh counter runs on simulated time
    app.commit(lambda: setattr(app, "inputs", Inputs()))
    e0, t0 = app.scene.energy_j, app.scene.game_s
    app.scene.time_scale = 10
    app.scene.tick(0.1)
    if abs(app.scene.game_s - t0 - 1.0) > 1e-9:
        problems.append(f"game clock moved {app.scene.game_s - t0:.3f} s, expected 1 s at ×10")
    want = app.res.generator.power_electric * 1.0
    if abs(app.scene.energy_j - e0 - want) > 1e-6 * want:
        problems.append(f"MWh counter grew by {app.scene.energy_j - e0:.1f} J, expected {want:.1f} J")
    # the top board shows the running state, time speed, game clock and MWh produced
    app.scene.game_s = 2 * 3600 + 15 * 60 + 7
    app._draw_board()
    board = app.board.get("1.0", "end")
    for want_text in ("TROMPETEK", app.status()[0], "×10", "2:15:07 h elapsed", "MWh produced"):
        if want_text not in board:
            problems.append(f"top board is missing {want_text!r}: {board!r}")
    # save/load under a throwaway name so the player's quicksave is untouched
    app.commit(lambda: setattr(app.inputs, "head_height", 300 * FT))
    app.scene.game_s = 3 * 3600 + 125.0
    saved, saved_e, saved_t = copy.deepcopy(app.inputs), app.scene.energy_j, app.scene.game_s
    app.save("_selftest")
    app.commit(lambda: setattr(app, "inputs", Inputs()))
    app.scene.energy_j = app.scene.game_s = 0.0
    app.load("_selftest")
    if app.inputs != saved:
        problems.append("save/load round trip changed the design")
    if app.scene.energy_j != saved_e:
        problems.append("save/load lost the MWh produced")
    if app.scene.game_s != saved_t:
        problems.append("save/load lost the game clock")
    # a damaged save: the load is refused with a message and the design is untouched
    path = os.path.join(app_mod.SAVE_DIR, "_selftest.json")
    with open(path, "w") as fh:
        fh.write('{"inputs": {"head_height": ')
    before, before_p = copy.deepcopy(app.inputs), dict(app.params)
    app.load("_selftest")
    if app.inputs != before or "Couldn't read the save" not in app.toast:
        problems.append(f"a corrupt save wasn't refused cleanly: {app.toast!r}")
    # a save with bad numbers: loads, with the bad values replaced
    with open(path, "w") as fh:
        fh.write('{"inputs": {"head_height": NaN, "riser_d": "x"}, "params": {"k_L": -5, "C0": 0}, '
                 '"game": {"energy_j": -1, "game_s": "x"}}')
    app.load("_selftest")
    if not (math.isfinite(app.inputs.head_height) and app.params["k_L"] >= 0 and "Fixed" in app.toast
            and app.scene.energy_j >= 0):
        problems.append(f"a save with bad numbers wasn't repaired: {app.toast!r}")
    app.commit(lambda: (setattr(app, "inputs", before), setattr(app, "params", before_p)))
    for leftover in (path, path + ".tmp"):
        try:
            os.remove(leftover)
        except OSError:
            pass
    # identify badges on both pages, every time-dilation step, extreme speed frames
    from . import theme as T
    app.commit(lambda: setattr(app, "inputs", Inputs()))
    for page in range(len(app.sections())):
        app.ident_on = True
        app._update_ident()
        n = len(app.canvas.find_withtag("ident"))
        settings = [c for c in app.controls() if hasattr(c, "target")]     # tool rows have no spot
        if n < 2 * len(settings) * 0.7:      # rect + number per control (most have a spot)
            problems.append(f"identify drew too few badges on page {app.page}: {n} items")
        app.toggle_page()
    app.ident_on = False
    app._update_ident()
    for i in range(len(T.TIME_SCALES)):
        app.set_time(i)
        app.scene.time_scale = T.TIME_SCALES[i]
        app.scene.tick(0.1)
    app.set_time(99)
    if app.scene.time_scale != 50 or T.TIME_SCALES[app.time_i] != 50:
        problems.append("time dilation did not clamp at x50")
    app.set_time(T.TIME_SCALES.index(10))
    # quit needs two presses: one press must not close the window
    app.quit_armed = False
    class _E:  # minimal key event
        keysym, char, state = "q", "q", 0
    app._on_key(_E())
    if not app.quit_armed:
        problems.append("first Q did not arm quit")
    _E.keysym, _E.char = "x", "x"
    app._on_key(_E())
    if app.quit_armed:
        problems.append("another key did not cancel quit")
    problems += _check_library(app, _E)
    return problems


def _check_library(app, E):
    """OTHER → Trompe Library: ENTER opens it, each site loads exactly, Z undoes, Esc closes."""
    from physics.library import SITES
    problems = []
    app.commit(lambda: setattr(app, "inputs", Inputs()))
    before = copy.deepcopy(app.inputs)
    app.set_page("other")
    E.keysym, E.char = "Return", "\r"
    app._on_key(E())
    if not app.library_on:
        return ["ENTER on Trompe Library did not open it"]
    for i, site in enumerate(SITES):
        E.keysym, E.char = "Down" if i else "Up", ""
        if i:
            app._on_key(E())
        else:
            app.lib_sel = 0
        E.keysym, E.char = "Return", "\r"
        app._on_key(E())
        app.root.update()
        if app.inputs != site.make_inputs():
            problems.append(f"loading {site.name} did not set its design")
        if not app.res.running:
            problems.append(f"{site.name} does not run")
        if "loaded" not in app.menu.get("1.0", "end"):
            problems.append(f"library did not mark {site.name} as loaded")
    app.commit(lambda: setattr(app.inputs, "air_temp", app.inputs.air_temp + 1))
    if "edited" not in app.menu.get("1.0", "end"):
        problems.append("library did not mark the loaded site as edited")
    for _ in range(len(SITES) + 1):
        app.undo()
    if app.inputs != before:
        problems.append("undo did not walk back through the loaded sites")
    E.keysym, E.char = "Escape", ""
    app._on_key(E())
    if app.library_on:
        problems.append("Esc did not close the library")
    app.activate("library")
    app.close_library()
    return problems


if __name__ == "__main__":
    sys.exit("run via main.py --selftest")
