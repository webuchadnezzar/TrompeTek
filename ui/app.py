"""Main window: scene, power bar, readouts, status log, and the menu."""
import copy
import json
import math
import os
import re
import sys
import time
import tkinter as tk
import traceback

from physics import Inputs, solve, default_params, ASSUMPTIONS, CATALOG, CATALOG_LIST, NOT_YET_MODELLED
from physics import units as U
from physics.failures import render
from physics.model import to_dict, from_dict, SaveError, MODEL_VERSION
from physics.library import SITES
from . import theme as T
from .controls import MAIN, ENVIRONMENT, GENERATOR, OTHER, Action, advanced, nudge, show
from .scene import Scene, game_clock

CANVAS_W, CANVAS_H = 880, 540
FPS = 30
MAX_DT = 0.1          # clamp long frames (window drag, sleep) so animation never jumps
VERSION = "0.8.0"
READOUTS_W = 58          # characters across the readouts box
HISTORY = 200
WEB = sys.platform == "emscripten"   # the browser version (Pyodide): files last until the page reloads
SAVE_DIR = os.path.expanduser("~/Library/Application Support/TrompeTek")
ERROR_LOG = os.path.join(SAVE_DIR, "errors.log")
_OLD_SAVE_DIR = os.path.expanduser("~/Library/Application Support/Trompe Builder")
if os.path.isdir(_OLD_SAVE_DIR) and not os.path.exists(SAVE_DIR):
    try:
        os.rename(_OLD_SAVE_DIR, SAVE_DIR)     # saves from before the rename
    except OSError:
        pass
_NUM = re.compile(r"(-?\d+(?:[.,]\d+)*)")


PAGE_ORDER = ("main", "gen", "env", "advanced", "other")
PAGE_NAMES = {"main": "main", "gen": "generator", "env": "environment", "advanced": "advanced", "other": "other"}
PAGE_NOTES = {
    "main": "your trompe",
    "gen": "air line and generator",
    "env": "the site: you find these",
    "advanced": "model assumptions",
    "other": "tools",
}
HELP_KEYS = [("↑ ↓", "select a row"), ("← →", "adjust   (shift = ×10)"), ("1-9", "jump to a row in this section"),
             ("TAB", "next section"), ("ENTER", "open a tool (OTHER) / load a trompe"), ("U", "imperial / metric"),
             ("[ ]", "slow / speed up time"), ("A", "assumptions list"), ("F", "failure catalog"),
             ("I", "identify items on the drawing"), ("Z / Y", "undo / redo"), ("S / L", "quick save / load"),
             ("D", "failure dialogs on/off"), ("R", "reset"), ("H", "show / hide this help"),
             ("Q Q", "quit (press twice)")]

def _counter(v, fallback):
    """A saved game counter (energy, elapsed time): a finite number >= 0, else the fallback."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return fallback
    return f if math.isfinite(f) and f >= 0 else fallback


class App:
    def __init__(self, root):
        self.root = root
        root.title("TrompeTek")
        root.configure(bg=T.BG)
        root.resizable(False, False)
        self.inputs, self.params = Inputs(), default_params()
        self.system = "imperial"
        self.sel = 0              # index into every row on the panel (all three sections)
        self.help_on = False
        self.overlay_kind = None
        self.errors = []
        self.undo_stack, self.redo_stack = [], []
        self.prev_fail_ids = set()
        self.dialogs_on = True
        self.dialog_queue = []
        self.toast = ""
        self.time_i = T.TIME_SCALES.index(10)
        self.ident_on = False
        self.quit_armed = False
        self._last_t = time.perf_counter()
        self._click_n = 0
        self.library_on = False   # the Trompe Library replaces the rows on the panel
        self.lib_sel = 0
        self.loaded_site = None   # (site key, inputs as loaded) for the LOADED / edited marker
        root.report_callback_exception = self._on_error

        left = tk.Frame(root, bg=T.BG)
        left.grid(row=0, column=0, sticky="n", padx=(8, 4), pady=8)
        right = tk.Frame(root, bg=T.BG)
        right.grid(row=0, column=1, sticky="ns", padx=(4, 8), pady=8)

        self.canvas = tk.Canvas(left, width=CANVAS_W, height=CANVAS_H, bg=T.BG, highlightthickness=1,
                                highlightbackground=T.DIM)
        self.canvas.pack()
        self.bar = tk.Canvas(left, width=CANVAS_W, height=44, bg=T.BG, highlightthickness=0)
        self.bar.pack(pady=(6, 2))
        bottom = tk.Frame(left, bg=T.BG)
        bottom.pack(fill="x")
        txt = dict(bg=T.BG, fg=T.FG, font=T.FONT_SMALL, relief="flat", highlightthickness=1,
                   highlightbackground=T.DIM, wrap="word", cursor="arrow", takefocus=0)
        self.readouts = tk.Text(bottom, width=READOUTS_W, height=14, **txt)
        self.readouts.pack(side="left")
        self.log = tk.Text(bottom, width=62, height=14, **txt)
        self.log.pack(side="left", padx=(6, 0))
        # right panel: every adjustable row on top, settings pinned to the bottom, help (H) laid over both.
        # height=1 lets the panel stretch to the left column's height instead of setting the window's.
        # game title + status board (running state, time speed, game clock, MWh) on top of the panel
        self.board = tk.Text(right, width=56, height=5, **txt)
        self.board.pack(side="top", fill="x", pady=(0, 6))
        self._board_key = None
        self.settings = tk.Text(right, width=56, height=5, **txt)
        self.settings.pack(side="bottom", fill="x", pady=(6, 0))
        self.menu = tk.Text(right, width=56, height=1, **txt)
        self.menu.pack(side="top", fill="both", expand=True)
        self.help = tk.Text(right, **{**txt, "highlightthickness": 2, "highlightbackground": T.FG,
                                      "padx": 8, "pady": 8})
        for w, bold in ((self.readouts, T.FONT_SMALL_B), (self.log, T.FONT_SMALL_B), (self.menu, T.FONT_SMALL_B),
                        (self.settings, T.FONT_SMALL_B), (self.help, T.FONT_SMALL_B), (self.board, T.FONT_SMALL_B)):
            for col, tag in ((T.RED, "FAIL"), (T.ORANGE, "WARN"), (T.CYAN, "INFO"), (T.FG, "OK"),
                             (T.DIM, "dim"), (T.YELLOW, "hi"), (T.WHITE, "white"), (T.LABEL, "lab")):
                w.tag_configure(tag, foreground=col)
            w.tag_configure("val", foreground=T.VALUE, font=bold)    # values the player sets: bold green
            w.tag_configure("res", foreground=T.LABEL, font=bold)    # values the model computes: bold yellow
            w.tag_configure("big", font=T.FONT_BIG)
            w.tag_configure("bold", font=bold)
            w.tag_configure("sel", background=T.FG, foreground=T.BG)

        self.overlay = tk.Text(left, bg=T.BG, fg=T.FG, font=T.FONT_SMALL, wrap="word", relief="flat",
                               highlightthickness=2, highlightbackground=T.FG, padx=14, pady=10, takefocus=0)
        for col, tag in ((T.RED, "FAIL"), (T.ORANGE, "WARN"), (T.CYAN, "INFO"), (T.DIM, "dim"),
                         (T.YELLOW, "hi")):
            self.overlay.tag_configure(tag, foreground=col)
        self.overlay.tag_configure("big", font=T.FONT_BIG)

        self.scene = Scene(self.canvas, CANVAS_W, CANVAS_H)
        root.bind_all("<Key>", self._on_key)
        self.recompute()
        self._loop()

    # ---------------------------------------------------------------- core --
    @staticmethod
    def sections():
        return [("main", MAIN), ("gen", GENERATOR), ("env", ENVIRONMENT), ("advanced", advanced()),
                ("other", OTHER)]

    def all_controls(self):
        return [c for _, cs in self.sections() for c in cs]

    def _offset(self, page):
        n = 0
        for pg, cs in self.sections():
            if pg == page:
                return n
            n += len(cs)
        raise KeyError(page)

    @property
    def page(self):
        """The section the selected row is in."""
        n = self.sel
        for pg, cs in self.sections():
            if n < len(cs):
                return pg
            n -= len(cs)
        return PAGE_ORDER[-1]

    def controls(self):
        """The rows of the selected row's section (numbered 1.. on the panel and the drawing)."""
        return dict(self.sections())[self.page]

    # ---- state changes go through here: snapshot for undo, then recompute ----
    def _snapshot(self):
        return copy.deepcopy(self.inputs), dict(self.params)

    def commit(self, change):
        """Apply a design change with undo support. `change` mutates inputs/params."""
        before = self._snapshot()
        change()
        if self._snapshot() != before:
            self.undo_stack.append(before)
            del self.undo_stack[:-HISTORY]
            self.redo_stack.clear()
        self.recompute()

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self._snapshot())
            self.inputs, self.params = self.undo_stack.pop()
            self.recompute()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self._snapshot())
            self.inputs, self.params = self.redo_stack.pop()
            self.recompute()

    def save(self, name="quicksave"):
        path = os.path.join(SAVE_DIR, f"{name}.json")
        game = {"energy_j": self.scene.energy_j, "game_s": self.scene.game_s}
        tmp = path + ".tmp"
        try:
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(tmp, "w") as fh:      # write aside, then swap in: a crash can't leave half a save
                json.dump({**to_dict(self.inputs, self.params), "game": game}, fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, path)
        except OSError as e:
            self.toast = f"Couldn't save ({e.strerror or e}). Your last save is unchanged."
        else:
            self.toast = ("Saved. In the browser a save lasts until you refresh the page." if WEB
                          else f"Saved to {path}")
        self._draw_log()

    def load(self, name="quicksave"):
        path = os.path.join(SAVE_DIR, f"{name}.json")
        if not os.path.exists(path):
            self.toast = "No quicksave yet (press S to save)."
            self._draw_log()
            return
        notes = []
        try:
            with open(path) as fh:
                data = json.load(fh)
            inp, prm = from_dict(data, notes)
            game = data.get("game", {})
            if not isinstance(game, dict):
                game = {}
            energy = _counter(game.get("energy_j"), self.scene.energy_j)
            game_s = _counter(game.get("game_s"), self.scene.game_s)
        except (OSError, UnicodeDecodeError, ValueError, SaveError) as e:   # JSONDecodeError is a ValueError
            self.toast = f"Couldn't read the save ({e}). Nothing was changed."
            self._draw_log()
            return
        self.scene.energy_j, self.scene.game_s = energy, game_s
        self.commit(lambda: (setattr(self, "inputs", inp), setattr(self, "params", prm)))
        fixed = f" Fixed {len(notes)} bad value{'s' if len(notes) != 1 else ''}: {notes[0]}" if notes else ""
        self.toast = f"Loaded {'your save' if WEB else path}.{fixed}"
        self._draw_log()

    def recompute(self):
        self.res = solve(self.inputs, self.params)
        self._failure_events()
        self.scene.update(self.inputs, self.params, self.res, self.system)
        self._draw_bar()
        self._draw_readouts()
        self._draw_log()
        self._draw_menu()
        if self.overlay_kind:
            self._show_overlay(self.overlay_kind)

    def _loop(self):
        # Real-clock, frame-rate-independent animation. A future time-stepping
        # physics engine (L2) will run fixed steps from an accumulator here.
        now = time.perf_counter()
        dt = min(now - self._last_t, MAX_DT)
        self._last_t = now
        self.scene.time_scale = T.TIME_SCALES[self.time_i]
        self.scene.tick(dt)
        self._draw_board()
        self.root.after(int(1000 / FPS), self._loop)

    # ------------------------------------------------------------- events --
    def _failure_events(self):
        """Dialog policy: entering a FAIL state pops a dialog; WARN/INFO go to the log."""
        ids = {f for f, _ in self.res.failures}
        entered = ids - self.prev_fail_ids
        self.prev_fail_ids = ids
        details = dict(self.res.failures)
        for fid in entered:
            if CATALOG[fid].severity == "FAIL" and self.dialogs_on:
                self.dialog_queue.append((fid, details[fid]))
        if self.dialog_queue and self.overlay_kind != "dialog":
            self._show_overlay("dialog")

    def _on_error(self, exc, val, tb):
        msg = "".join(traceback.format_exception(exc, val, tb))
        self.errors.append(msg)
        sys.stderr.write(msg)
        try:                                   # keep a record: the packaged app has no console
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(ERROR_LOG, "a") as fh:
                fh.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')}  v{VERSION}\n{msg}")
        except OSError:
            pass

    # ---------------------------------------------------------------- keys --
    def _on_key(self, e):
        ks, ch = e.keysym, (e.char or "").lower()
        shift = bool(e.state & 0x1)
        ctrls = self.controls()
        if self.overlay_kind == "dialog" and ks in ("Return", "Escape", "space"):
            self._dismiss_dialog()
            return "break"
        if ch != "q" and self.quit_armed:
            self.quit_armed = False
            self.toast = ""
            self._draw_log()
        if self.library_on and not self.help_on and self._library_key(ks, ch):
            return "break"
        if ks == "Escape":
            if self.help_on:
                self.toggle_help()
            else:
                self._hide_overlay()
        elif ks in ("Return", "KP_Enter"):
            ctl = self.all_controls()[self.sel]
            if isinstance(ctl, Action):
                self.activate(ctl.key)
        elif ks in ("Up", "Down"):
            self._select((self.sel + (1 if ks == "Down" else -1)) % len(self.all_controls()))
        elif ks in ("Left", "Right") or ch in ("-", "+", "=", "_"):
            d = 1 if (ks == "Right" or ch in ("+", "=")) else -1
            self._nudge(self.sel, d, shift or ch in ("_", "+"))
        elif ks == "Tab":
            self.toggle_page()
            return "break"
        elif ch.isdigit() and ch != "0":
            i = int(ch) - 1
            if i < len(ctrls):
                self._select(self._offset(self.page) + i)
        elif ch == "h":
            self.toggle_help()
        elif ch in ("[", ","):
            self.set_time(self.time_i - 1)
        elif ch in ("]", "."):
            self.set_time(self.time_i + 1)
        elif ch == "i":
            self.ident_on = not self.ident_on
            self._update_ident()
        elif ch == "u":
            self.toggle_units()
        elif ch == "a":
            self._toggle_overlay("assumptions")
        elif ch == "f":
            self._toggle_overlay("failures")
        elif ch == "r":
            self.scene.energy_j = 0.0
            self.scene.game_s = 0.0
            self.commit(lambda: (setattr(self, "inputs", Inputs()), setattr(self, "params", default_params())))
        elif ch == "z" and not shift:
            self.undo()
        elif ch == "y" or (ch == "z" and shift):
            self.redo()
        elif ch == "s":
            self.save()
        elif ch == "l":
            self.load()
        elif ch == "d":
            self.dialogs_on = not self.dialogs_on
            if not self.dialogs_on:
                self.dialog_queue.clear()
                if self.overlay_kind == "dialog":
                    self._hide_overlay()
            self.toast = f"Failure dialogs {'ON' if self.dialogs_on else 'OFF'}."
            self._draw_log()
        elif ch == "q":
            if self.quit_armed:
                self.root.destroy()
                return
            self.quit_armed = True
            self.toast = "Press Q again to quit (any other key cancels)."
            self._draw_log()

    def set_time(self, i):
        self.time_i = max(0, min(len(T.TIME_SCALES) - 1, i))
        self._draw_settings()

    def _update_ident(self):
        items = None
        if self.ident_on:
            local = self.sel - self._offset(self.page)
            items = [(i + 1, c.key, i == local) for i, c in enumerate(self.controls())]
        self.scene.set_ident(items)

    def _nudge(self, g, direction, big=False):
        """Step row g (index over the whole panel). On a tool row, ◀ ▶ open it."""
        ctrl = self.all_controls()[g]
        self.sel = g
        if isinstance(ctrl, Action):
            self.activate(ctrl.key)
            return
        self.commit(lambda: nudge(ctrl, self.inputs, self.params, direction, big, self.system))

    def adjust(self, idx, direction, big=False):
        """Step row idx of the current section."""
        self._nudge(self._offset(self.page) + idx, direction, big)

    def toggle_page(self, step=1):
        i = PAGE_ORDER.index(self.page)
        self.set_page(PAGE_ORDER[(i + step) % len(PAGE_ORDER)])

    def set_page(self, page):
        """Jump the selection to the first row of a section."""
        self._select(self._offset(page))

    # ------------------------------------------------------------ library --
    def activate(self, key):
        """Open a tool row from the OTHER section."""
        if key == "library":
            self.open_library()

    def open_library(self):
        self.library_on = True
        if self.loaded_site:
            self.lib_sel = next(i for i, s in enumerate(SITES) if s.key == self.loaded_site[0])
        self._draw_menu()

    def close_library(self):
        self.library_on = False
        self._draw_menu()

    def load_site(self, i):
        """Replace the design with a real trompe (undoable). Assumptions go back to the defaults."""
        site = SITES[i]
        self.lib_sel = i
        inp = site.make_inputs()
        self.scene.energy_j = 0.0
        self.scene.game_s = 0.0
        self.loaded_site = (site.key, copy.deepcopy(inp))
        self.commit(lambda: (setattr(self, "inputs", inp), setattr(self, "params", default_params())))
        self.toast = f"Loaded {site.name} ({site.years}). Values marked est are guesses; Z undoes."
        self._draw_log()

    def _library_key(self, ks, ch):
        """Keys while the library is open. Returns True if handled."""
        n = len(SITES)
        if ks in ("Up", "Down"):
            self.lib_sel = (self.lib_sel + (1 if ks == "Down" else -1)) % n
            self._draw_menu()
        elif ks in ("Return", "KP_Enter", "Right"):
            self.load_site(self.lib_sel)
        elif ks in ("Escape", "BackSpace", "Left", "Tab"):
            self.close_library()
        elif ch.isdigit() and 0 < int(ch) <= n:
            self.lib_sel = int(ch) - 1
            self._draw_menu()
        else:
            return False
        return True

    def toggle_help(self):
        self.help_on = not self.help_on
        if self.help_on:
            self._draw_help()
            self.help.place(x=0, y=0, relwidth=1, relheight=1)
            self.help.lift()
        else:
            self.help.place_forget()

    def toggle_units(self):
        self.system = "metric" if self.system == "imperial" else "imperial"
        self.recompute()

    # ---------------------------------------------------------------- menu --
    def _clickable(self, w, text, tag_extra, cb):
        tag = f"click{self._click_n}"
        self._click_n += 1
        w.insert("end", text, (tag,) + tag_extra)
        w.tag_bind(tag, "<Button-1>", lambda e: cb())

    @staticmethod
    def _clear(w):
        w.config(state="normal")
        w.delete("1.0", "end")
        for t in w.tag_names():
            if t.startswith("click"):
                w.tag_delete(t)

    def _draw_menu(self):
        """Every adjustable row, in three sections. Settings and help are drawn separately."""
        if self.library_on:
            self._draw_library()
            return
        m = self.menu
        self._clear(m)
        self._click_n = 0
        g = 0
        sel_line = None
        cur = self.page
        for pg, ctrls in self.sections():
            on = pg == cur
            m.insert("end", "\n ")
            self._clickable(m, f"{PAGE_NAMES[pg].upper()}", ("hi",) if on else ("lab",),
                            lambda pg=pg: self.set_page(pg))
            m.insert("end", f"  {PAGE_NOTES[pg]}\n", ("dim",))
            m.insert("end", " " + "-" * 54 + "\n", ("dim",))
            for i, ctl in enumerate(ctrls):
                label = ctl.label if len(ctl.label) <= 34 else ctl.label[:33] + "…"
                selected = g == self.sel
                row_tags = ("sel",) if selected else ()
                if selected:
                    sel_line = m.index("end-1c").split(".")[0]
                hint = f"{ctl.hint} ENTER ▶" if isinstance(ctl, Action) else ""
                width = 34 - max(0, len(hint) - 15)         # a long tool hint takes room from the label
                m.insert("end", " ")
                self._clickable(m, f"{i + 1:>2} {label:<{width}}", row_tags or ("lab",), lambda g=g: self._select(g))
                m.insert("end", " ")
                if isinstance(ctl, Action):
                    self._clickable(m, f"{hint:>15}", row_tags or ("hi",),
                                    lambda k=ctl.key: self.activate(k))
                    m.insert("end", "\n")
                    g += 1
                    continue
                val = show(ctl, self.inputs, self.params, self.system)
                self._clickable(m, "◀", ("hi",), lambda g=g: self._nudge(g, -1))
                self._value(m, f"{val:>11}", row_tags)
                self._clickable(m, "▶", ("hi",), lambda g=g: self._nudge(g, +1))
                m.insert("end", "\n")
                g += 1
        m.config(state="disabled")
        if sel_line:
            m.see(f"{sel_line}.0")
        self._draw_settings()

    def status(self):
        """(text, colour tag) for the running state shown on the board."""
        r = self.res
        if r.running:
            return ("RUNNING (with problems)", "WARN") if r.worst == "WARN" else ("RUNNING", "OK")
        return ("FAILED", "FAIL") if r.worst == "FAIL" else ("NOT RUNNING", "FAIL")

    def _draw_board(self):
        """Game title, then the running state, time speed, game clock and MWh produced.
        Redrawn only when something on it changes (it is called every frame)."""
        if not getattr(self, "res", None):
            return
        sc = self.scene
        ttl, tag = self.status()
        speed = f"×{sc.time_scale:g}" + ("  (real time)" if sc.time_scale == 1 else "")
        mwh = sc.energy_j / 3.6e9
        key = (ttl, speed, game_clock(sc.game_s), f"{mwh:,.{4 if mwh < 1 else 2}f} MWh")
        if key == self._board_key:
            return
        self._board_key = key
        b = self.board
        b.config(state="normal")
        b.delete("1.0", "end")
        b.insert("end", " TROMPETEK", ("big",))
        b.insert("end", f"  v{VERSION}  sandbox\n", ("dim",))
        b.insert("end", f" {ttl}\n", (tag, "bold"))
        b.insert("end", " TIME ", ("lab",))
        self._value(b, speed)                           # the player sets the speed ([ ]): green
        b.insert("end", "   ", ())
        self._value(b, key[2], computed=True)
        b.insert("end", " elapsed\n", ("lab",))
        b.insert("end", " ", ())
        self._value(b, key[3], computed=True)
        b.insert("end", " produced", ("lab",))
        b.config(state="disabled")

    def _draw_library(self):
        """The Trompe Library in place of the rows: real sites, then the highlighted one in detail."""
        m = self.menu
        self._clear(m)
        self._click_n = 0
        clk = self._clickable
        m.insert("end", " TROMPE LIBRARY", ("big",))
        m.insert("end", "  real air compressors\n", ("dim",))
        m.insert("end", " ")
        clk(m, "◀ back", ("hi",), self.close_library)
        m.insert("end", "  (Esc)    ↑↓ pick   ENTER or click to load\n", ("dim",))
        m.insert("end", " " + "-" * 54 + "\n", ("dim",))
        edited = self.loaded_site and self.loaded_site[1] != self.inputs
        for i, site in enumerate(SITES):
            on = i == self.lib_sel
            mark = ""
            if self.loaded_site and self.loaded_site[0] == site.key:
                mark = " ◀ edited" if edited else " ◀ loaded"
            m.insert("end", " ")
            clk(m, f"{i + 1:>2} {site.name:<28}{site.years:>10}", ("sel",) if on else ("lab",),
                lambda i=i: self.load_site(i))
            m.insert("end", f"{mark}\n", ("hi",))
        site = SITES[self.lib_sel]
        m.insert("end", " " + "-" * 54 + "\n", ("dim",))
        m.insert("end", f" {site.name}\n", ("hi",))
        m.insert("end", f" {site.place} · {site.years}\n", ("lab",))
        m.insert("end", f" {site.summary}\n\n", ("dim",))
        self._draw_record_vs_model(m, site)
        for line in site.record:
            m.insert("end", f"  • {line}\n", ("dim",))
        m.insert("end", "\n DESIGN IT LOADS  ", ("lab",))
        m.insert("end", "rec", ("OK",))
        m.insert("end", " = from the record, ", ("dim",))
        m.insert("end", "est", ("WARN",))
        m.insert("end", " = a guess\n", ("dim",))
        inp = site.make_inputs()
        ctrls = {c.key: c for c in self.all_controls() if not isinstance(c, Action) and c.target == "input"}
        for _, cs in self.sections():
            for c in cs:
                if isinstance(c, Action) or c.target != "input":
                    continue
                rec = c.key in site.documented
                label = c.label if len(c.label) <= 30 else c.label[:29] + "…"
                m.insert("end", f"  {label:<30}", ("lab",))
                self._value(m, f"{show(ctrls[c.key], inp, self.params, self.system):>13}")
                m.insert("end", "  rec\n" if rec else "  est\n", ("OK",) if rec else ("WARN",))
                note = site.notes.get(c.key)
                if note:
                    m.insert("end", f"     {note}\n", ("dim",))
        m.insert("end", "\n Model assumptions reset to their defaults on load.\n", ("dim",))
        m.insert("end", " Sources: " + "; ".join(site.sources) + "\n", ("dim",))
        m.config(state="disabled")
        self._draw_settings()

    def _site_result(self, site):
        """The model's answer for a site as loaded (default assumptions), cached per site."""
        cache = self.__dict__.setdefault("_lib_cache", {})
        if site.key not in cache:
            cache[site.key] = solve(site.make_inputs(), default_params())
        return cache[site.key]

    def _draw_record_vs_model(self, m, site):
        """What the real plant did next to what the model makes of it."""
        r, rec, sy = self._site_result(site), site.measured, self.system
        f = lambda k, v: "—" if v is None else U.fmt(k, v, sy)
        m.insert("end", f" {'RECORD vs MODEL':<22}{'record':>13}{'model':>16}\n", ("lab",))
        rows = [("Air pressure", f("pressure", rec.get("p_gauge")), f("pressure", r.p_gauge)),
                ("Water used", f("flow", rec.get("q_water")), f("flow", r.q_water)),
                ("Air made", f("airflow_std", rec.get("air_std")), f("airflow_std", r.air_produced_std)),
                ("Efficiency", f("percent", rec.get("efficiency")), f"{r.efficiency_gross * 100:.0f} %"),
                ("  after dissolving", "", f"{r.efficiency * 100:.0f} %")]
        for label, a, b in rows:
            m.insert("end", f"  {label:<20}", ("lab",))
            m.insert("end", f"{a:>13}", ("hi",))
            self._value(m, f"{b:>16}", computed=True)
            m.insert("end", "\n")
        m.insert("end", "  Old tests reported efficiency before any air dissolved; the model's\n"
                        "  matching figure is first, what it delivers after dissolving below.\n", ("dim",))

    def _draw_settings(self):
        """Units, time and the help hint, pinned to the bottom of the panel."""
        m = self.settings
        self._clear(m)
        clk = self._clickable
        m.insert("end", " " + "=" * 54 + "\n", ("dim",))
        m.insert("end", " units  ", ("lab",))
        clk(m, "IMPERIAL", ("hi",) if self.system == "imperial" else ("dim",),
            lambda: self.system != "imperial" and self.toggle_units())
        m.insert("end", " / ", ("dim",))
        clk(m, "METRIC", ("hi",) if self.system == "metric" else ("dim",),
            lambda: self.system != "metric" and self.toggle_units())
        m.insert("end", "   (U)\n", ("dim",))
        m.insert("end", " time   ", ("lab",))
        clk(m, "◀", ("hi",), lambda: self.set_time(self.time_i - 1))
        sc = T.TIME_SCALES[self.time_i]
        m.insert("end", f" ×{sc:g} ", ("val",))
        clk(m, "▶", ("hi",), lambda: self.set_time(self.time_i + 1))
        m.insert("end", ("  ×1 = real time" if sc != 1 else "  real time") + "   ([ ])\n", ("dim",))
        m.insert("end", " keys   ", ("lab",))
        clk(m, "H", ("hi",), self.toggle_help)
        m.insert("end", "  show controls    click ◀ ▶ to adjust", ("dim",))
        m.config(state="disabled")

    def _draw_help(self):
        h = self.help
        self._clear(h)
        h.insert("end", " CONTROLS\n", ("big",))
        h.insert("end", " " + "=" * 52 + "\n\n", ("dim",))
        for k, d in HELP_KEYS:
            h.insert("end", f" {k:>5}  ", ("hi",))
            h.insert("end", f"{d}\n", ("dim",))
        h.insert("end", "\n Mouse: click a row to select it, ◀ ▶ to adjust,\n"
                        " a section name to jump to it.\n\n", ("dim",))
        h.insert("end", " Press H or Esc to close.", ("hi",))
        h.config(state="disabled")

    def _select(self, i):
        self.sel = i
        self._draw_menu()
        self._update_ident()

    @staticmethod
    def _value(w, text, tags=(), computed=False):
        """Insert a value: numbers bold green if the player sets them, bold yellow if the model computes
        them (computed=True); units/words yellow. A row's own tags override."""
        if tags:
            w.insert("end", text, tags)
            return
        for k, part in enumerate(_NUM.split(text)):
            if part:
                w.insert("end", part, (("res" if computed else "val"),) if k % 2 else ("lab",))

    # ------------------------------------------------------------ readouts --
    def _draw_readouts(self):
        r, s, w = self.res, self.system, self.readouts
        f = lambda k, v, d=None: U.fmt(k, v, s, d)
        rows = [
            ("AIR PRESSURE", f("pressure", r.p_gauge), "hi"),
            ("AIR PRODUCED", f("airflow", r.air_produced, 2 if s == "metric" else 1) + " · "
                             + f("airflow_std", r.air_produced_std, 2 if s == "metric" else 1), "hi"),
            ("AIR DELIVERED", f("airflow", r.air_delivered, 2 if s == "metric" else 1) + " · "
                              + f("airflow_std", r.air_delivered_std, 2 if s == "metric" else 1), None),
            ("  vented / short", f"{f('airflow', r.air_blowoff, 2 if s == 'metric' else 1)} / "
                                 f"{f('airflow', r.air_deficit, 2 if s == 'metric' else 1)}", "dim"),
            ("EFFICIENCY", f"{r.efficiency * 100:.0f} % ({r.efficiency_gross * 100:.0f} % if none dissolved)", "hi"),
            ("WATER USED / SPILLED", f"{f('flow', r.q_water)} / {f('flow', r.q_overflow)}", None),
            ("WATER POWER", f("power", r.power_water), None),
            ("AIR POWER isoth / elec eq", f"{f('power', r.power_air)} / {f('power', r.electric_equiv)}", None),
            ("AIR AT GENERATOR", self._line_text(), None),
            ("GENERATOR (estimate)", self._gen_text(), "hi"),
            ("AIR SWALLOWED (% of water)", f"{r.air_ratio_eff * 100:.1f}% (limit {r.air_ratio_req * 100:.0f}%)", None),
            ("DOWNCOMER WATER SPEED", f("velocity", r.v_water_down), None),
            ("BUBBLE SPEED top / bottom", f"{f('velocity', r.v_bubble_top)} / {f('velocity', r.v_bubble_bottom)}",
             None),
            ("AIR AT INTAKE (void)", f"{r.void_top * 100:.0f} %", None),
            ("BUBBLE TRIP TIME", f"{r.transit_time:.0f} s", "dim"),
            ("AIR DISSOLVED (lost)", f"{r.dissolved_frac * 100:.1f} %", None),
            ("O₂ IN DELIVERED AIR", f"{r.o2_frac * 100:.2f} %", None),
            ("DEW POINT in line / 1 atm", f"{f('temp', r.dew_point_pressure)} / {f('temp', r.dew_point_atm)}", None),
            ("AIR RH at 1 atm, air temp", f"{r.rh_expanded * 100:.0f} %", None),
            ("MOISTURE REMOVED" if r.moisture_removed >= 0 else "MOISTURE PICKED UP",
             f("liquid_day", abs(r.moisture_removed) / 1000.0), None),
            ("FREE-FALL IN DOWNCOMER", f("length_f", r.free_fall), None),
            ("STORED AIR", f("volume", r.storage_free) + " free", "dim"),
            ("SOLVE TIME", f"{r.solve_ms:.1f} ms", "dim"),
        ]
        w.config(state="normal")
        w.delete("1.0", "end")
        w.config(height=len(rows))
        for i, (k, v, _tag) in enumerate(rows):
            w.insert("end", f" {k} ", ("lab",))
            # dot leader to column 28, shortened when a long value would otherwise wrap the line
            dots = max(1, min(26 - len(k), READOUTS_W - 3 - len(k) - len(v)))
            w.insert("end", "." * dots + " ", ("dim",))
            self._value(w, v, computed=True)       # every readout is a model result
            if i < len(rows) - 1:
                w.insert("end", "\n")
        w.config(state="disabled")
        self.log.config(height=len(rows))

    def _line_text(self):
        """Pressure and temperature left at the end of the air line, and the pressure it lost."""
        ln, g = self.res.airline, self.res.generator
        f = lambda k, v, d=None: U.fmt(k, v, self.system, d)
        if ln is None:
            return "no air"
        if not ln.ok:
            return "line can't carry the air"
        p_in = g.p_in if g else ln.p_out
        return f"{f('pressure', p_in - self.res.p_atm)} · {f('temp', ln.t_out_c)} (−{f('dpressure', ln.dp)})"

    def _gen_text(self):
        """Electrical output of the expander-generator running on the delivered air."""
        g, t = self.res.generator, self.res.power_target
        f = lambda k, v, d=None: U.fmt(k, v, self.system, d)
        if g is None:
            return f"0 of {f('power_e', t)} (no air)"
        return (f"{g.power_electric / 1000:,.2f} of {f('power_e', t)} · "
                f"{f('energy', g.energy_j)}/{g.duration_s / 3600:,.0f} h")

    def _draw_bar(self):
        b, r = self.bar, self.res
        b.delete("all")
        b.create_text(2, 8, text="WHERE THE WATER POWER GOES", anchor="w", fill=T.DIM, font=T.FONT_TINY)
        segs = [("air", r.power_air, T.FG), ("friction", r.power_fric_down + r.power_fric_riser, T.AMBER),
                ("entry/exit", r.power_minor, T.YELLOW),
                ("dissolved+separation", r.power_dissolved + r.power_separation, T.CYAN),
                ("free-fall", r.power_freefall, T.WATER), ("mixing head", r.power_mixhead, T.WHITE),
                ("slip & mixing", max(r.power_other, 0), T.GREY)]
        total = sum(max(v, 0) for _, v, _ in segs)
        x0, x1, y0, y1 = 2, CANVAS_W - 2, 16, 30
        b.create_rectangle(x0, y0, x1, y1, outline=T.DIM)
        if total <= 0:
            b.create_text((x0 + x1) / 2, (y0 + y1) / 2, text="no flow", fill=T.RED, font=T.FONT_TINY)
            return
        x = x0
        lx = x0
        for name, v, col in segs:
            w = (x1 - x0) * max(v, 0) / total
            if w > 0.5:
                b.create_rectangle(x, y0, x + w, y1, fill=col, outline="")
            pct = max(v, 0) / total * 100
            label = f"■ {name} {pct:.0f}%"
            b.create_text(lx, 39, text=label, anchor="w", fill=col, font=T.FONT_TINY)
            lx += 8 + len(label) * 6.2
            x += w

    def _draw_log(self):
        r, w = self.res, self.log
        w.config(state="normal")
        w.delete("1.0", "end")
        if r.running and r.worst in ("", "INFO"):
            w.insert("end", " YOUR TROMPE IS RUNNING\n", ("OK", "big"))
        elif r.running:
            w.insert("end", " YOUR TROMPE IS STRUGGLING\n", ("WARN", "big"))
        else:
            w.insert("end", " YOUR TROMPE HAS FAILED\n", ("FAIL", "big"))
        order = {"FAIL": 0, "WARN": 1, "INFO": 2}
        for fid, detail in sorted(r.failures, key=lambda f: order[CATALOG[f[0]].severity]):
            m = CATALOG[fid]
            w.insert("end", f" [{m.severity}] ", (m.severity,))
            w.insert("end", f"{m.title}: ", (m.severity,))
            w.insert("end", render(detail, self.system) + "\n")
            if m.severity != "INFO":
                w.insert("end", f"   → {m.fix}\n", ("dim",))
        if not r.failures:
            w.insert("end", " > All is well. The air hums down the line.\n", ("OK",))
        if r.running:
            w.insert("end", f" > Bubbles take {r.transit_time:.0f} s to reach the chamber.\n", ("dim",))
        if r.residual and abs(r.residual) > 0.01:
            w.insert("end", f" ! Solver closure {r.residual * 100:.1f}% (numbers approximate)\n", ("WARN",))
        for note in r.input_notes:
            w.insert("end", f" ! {note}\n", ("WARN",))
        if self.toast:
            w.insert("end", f" {self.toast}\n", ("hi",))
        w.insert("end", " Press F for the full failure catalog.\n", ("dim",))
        w.config(state="disabled")

    # ------------------------------------------------------------ overlays --
    def _toggle_overlay(self, kind):
        if self.overlay_kind == kind:
            self._hide_overlay()
        else:
            self._show_overlay(kind)

    def _dismiss_dialog(self):
        if self.dialog_queue:
            self.dialog_queue.pop(0)
        if self.dialog_queue:
            self._show_overlay("dialog")
        else:
            self._hide_overlay()

    def _hide_overlay(self):
        self.overlay_kind = None
        self.overlay.place_forget()
        if self.dialog_queue:          # a pending failure dialog reappears after other overlays
            self._show_overlay("dialog")

    def _show_overlay(self, kind):
        if kind == "dialog" and not self.dialog_queue:   # nothing left to say: close instead
            self.overlay_kind = None
            self.overlay.place_forget()
            return
        self.overlay_kind = kind
        o = self.overlay
        o.config(state="normal")
        o.delete("1.0", "end")
        if kind == "dialog":
            fid, detail = self.dialog_queue[0]
            m = CATALOG[fid]
            o.insert("end", f"\n  ▓▓ {m.title.upper()} ▓▓\n\n", ("FAIL", "big"))
            o.insert("end", f"  {render(detail, self.system)}\n\n", ("hi",))
            o.insert("end", f"  WHAT HAPPENED\n  {m.cause}\n\n  WHAT IT MEANS\n  {m.effect}\n\n"
                            f"  HOW TO FIX IT\n  {m.fix}\n\n")
            more = len(self.dialog_queue) - 1
            o.insert("end", f"  [ENTER] continue" + (f"   ({more} more)" if more else "")
                     + "     [D] turn failure dialogs off\n", ("dim",))
        elif kind == "assumptions":
            o.insert("end", "ASSUMPTIONS IN THE MODEL\n", ("big",))
            o.insert("end", "Everything the math takes for granted. [ADJ] = editable in the GENERATOR, ENVIRONMENT or ADVANCED section of the right panel. "
                            "[?] = an uncertain number. Esc closes.\n\n", ("dim",))
            for a in ASSUMPTIONS:
                flags = ("[ADJ] " if a.adjustable else "") + ("[?] " if a.uncertain else "")
                o.insert("end", f"• {a.label}", ("hi",))
                if a.value is not None:
                    v = self.params.get(a.key, a.value)
                    val = f"{v:.2f}" if a.kind == "ratio" else U.fmt(a.kind, v, self.system)
                    o.insert("end", f" = {val}")
                if flags:
                    o.insert("end", f"  {flags}", ("WARN" if a.uncertain else "INFO",))
                o.insert("end", f"\n   {a.note}\n", ("dim",))
        else:
            active = {f for f, _ in self.res.failures}
            o.insert("end", "FAILURE CATALOG\n", ("big",))
            o.insert("end", "Every way this trompe can fail or misbehave. ◀ ACTIVE = happening now. Esc closes.\n\n",
                     ("dim",))
            for m in CATALOG_LIST:
                o.insert("end", f"[{m.severity}] {m.title}", (m.severity,))
                o.insert("end", f"  ({m.id})", ("dim",))
                if m.id in active:
                    o.insert("end", "  ◀ ACTIVE", ("hi",))
                o.insert("end", f"\n   Cause: {m.cause}\n   Fix: {m.fix}\n   Shows: {m.animation}\n", ("dim",))
            o.insert("end", "\nNOT YET MODELLED\n", ("hi",))
            for k, v in NOT_YET_MODELLED:
                o.insert("end", f" • {k}: {v}\n", ("dim",))
        o.config(state="disabled")
        o.place(in_=self.canvas, x=0, y=0, relwidth=1, relheight=1)
        o.lift()


def run(selftest=False):
    root = tk.Tk()
    app = App(root)
    if selftest:
        from .selftest import schedule
        schedule(app)
    root.mainloop()
    return app
