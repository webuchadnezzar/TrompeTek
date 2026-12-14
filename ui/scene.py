"""The trompe cross-section: a static drawing redrawn on every change, plus
animated particles driven by the model results.

Each failure mode has an animation in FAILURE_FX (one `_fx_*` method per mode).
The catalog text lives in physics/failures.py (`animation`).

Time: `tick(dt)` receives *simulated* seconds (real seconds × the time-dilation
factor). Things the model computes (bubble, jet and riser speeds) move at their
true speed on the drawing's scale, so ×1 is real time. Purely decorative motion
(puffs, pops, fizz, river ripples) runs on a cosmetic clock = sim time × COSMETIC,
tuned so ×10 looks lively.
"""
import bisect
import math
import random
import re
import tkinter.font as tkfont

from physics import units as U
from . import theme as T

COSMETIC = 0.1          # decorative-motion seconds per simulated second
DENSITY_PX = 55.0       # bubble spacing reference (bubbles per pixel of pipe stays constant)
G = 9.80665

_NUM = re.compile(r"(-?\d+(?:[.,]\d+)*)")

IDENT_STACK = {"intake": (-24, 0), "airline": (-24, 0), "chamber_side": (0, -22), "sky": (24, 0)}

# Where each control's number badge sits when IDENTIFY (I) is on: control key -> anchor
IDENT_ANCHOR = {
    "head_height": "downcomer_hi", "downcomer_d": "downcomer_lo", "tail_height": "riser_hi",
    "riser_d": "riser_lo", "river_flow": "river", "diversion": "headrace", "air_ratio": "intake",
    "min_bypass": "bypass",
    "chamber_d": "chamber_side", "chamber_len": "chamber_top", "power_target": "generator",
    "water_temp": "headrace", "air_temp": "sky", "air_rh": "sky", "baro_offset": "sky", "altitude": "ruler", "std_temp": "airline",
    "bubble_d0": "downcomer_mid", "v_gj": "downcomer_mid", "C0": "downcomer_mid",
    "alpha_max": "intake", "roughness": "downcomer_lo", "k_L": "downcomer_mid",
    "K_in": "intake", "K_riser_in": "riser_lo", "K_exit": "tailrace", "detrain": "chamber_side",
    "chamber_fill": "chamber_side", "electric_eff": "airline", "inlet_sat": "intake",
    "air_line_len": "airline", "air_line_d": "airline", "line_U": "airline", "line_K": "airline",
    "expander_eff": "generator", "generator_eff": "generator", "electrical_eff": "generator",
    "gen_duration": "generator",
}


# Failure id -> Scene method that animates it (customise animations there).
FAILURE_FX = {
    "BUBBLE_STALL": "_fx_stall", "AIR_BOUND": "_fx_stall",
    "AIR_REJECTED": "_fx_reject", "INLET_CHOKE": "_fx_reject",
    "SPILLWAY": "_fx_spill", "BLOW_OFF": "_fx_blowoff", "AIR_STARVED": "_fx_starved",
    "ICE": "_fx_ice", "WARM_WATER": "_fx_warm", "CAVITATION": "_fx_cavitation", "NO_HEAD": "_fx_no_head",
    "LINE_CONDENSATE": "_fx_drips", "EXPANDER_FROST": "_fx_frost",
}
# How every catalogued mode is presented (8-bit rule: animate only what reads as simple
# shapes; the rest is log text). Every FAIL also pops a dialog (ui/app.py).
PRESENTATION = {
    **{k: "animated" for k in FAILURE_FX},
    "FREE_FALL": "drawn (falling jet)", "HIGH_FRICTION": "drawn (amber pipe walls)",
    "CARRY_UNDER": "drawn (bubbles up the riser)", "FIZZY_TAILRACE": "drawn (heavy fizz)",
    "NO_PRESSURE": "drawn (gauge)", "DRY_RIVER": "drawn (thin or dotted dry river bypass)", "NO_AIR": "log", "LOW_EFFICIENCY": "log (power bar)",
    "MODEL_LIMIT": "log (numbers capped)", "DETRAINMENT": "log",
    "AIR_LINE_LOSS": "drawn (orange air line)", "AIR_LINE_CHOKED": "drawn (red air line, generator crossed out)",
}


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def pipe_px(d_m):
    return _clamp(5 + 9 * math.log2(1 + d_m * 100 / 5), 6, 46)


def game_clock(seconds):
    """Elapsed game time as hours:minutes:seconds; hours keep counting past 24 (e.g. 31:05:09 h)."""
    s = int(max(seconds, 0.0))
    return f"{s // 3600:,}:{s % 3600 // 60:02d}:{s % 60:02d} h"


class Scene:
    def __init__(self, canvas, w, h):
        self.c, self.W, self.H = canvas, w, h
        self.res = self.inp = self.prm = None
        self.system = "imperial"
        self.t = 0.0             # simulated seconds
        self.tc = 0.0            # cosmetic clock
        self.time_scale = 10.0
        self.ident = None        # [(number, key, selected)] when IDENTIFY is on
        self._fonts = {}
        self.bubbles = []        # [z_m, xoff(-1..1), direction(+1 down / -1 up)]
        self.parts = []          # generic particles (dicts)
        self.acc = {}            # spawn accumulators
        self.g = {}
        self.energy_j = 0.0      # electricity the generator has made, in simulated time (game state)
        self.game_s = 0.0        # game clock: simulated seconds played (game state; saved, reset with R)

    # ------------------------------------------------------------ geometry --
    def update(self, inp, prm, res, system):
        self.inp, self.prm, self.res, self.system = inp, prm, res, system
        self._layout()
        self._draw_static()
        self._draw_ident()
        H = inp.head_height
        self.bubbles = [b for b in self.bubbles if 0 <= b[0] <= H and (b[2] < 0 or res.air_in > 0)]

    def _layout(self):
        inp, W, Hc = self.inp, self.W, self.H
        g = {}
        top_e = max(inp.head_height, inp.tail_height, 1.0)
        fill = self.prm["chamber_fill"]
        ch_px = _clamp(26 + 14 * math.sqrt(inp.chamber_d), 32, 84)
        g["ch_bot"] = Hc - 22
        g["ch_top"] = g["ch_bot"] - ch_px
        g["y0"] = g["ch_bot"] - ch_px * fill
        g["s"] = (g["y0"] - 78) / top_e
        g["x_d"] = 200
        g["w_d"] = pipe_px(inp.downcomer_d)
        g["w_r"] = pipe_px(inp.riser_d)
        ch_w = _clamp(150 + 42 * math.log2(1 + inp.chamber_len), 175, 430)
        g["ch_x0"] = g["x_d"] - 45
        g["ch_x1"] = g["ch_x0"] + ch_w
        g["x_r"] = g["ch_x1"] - 55
        g["x_air"] = g["ch_x1"] - 16
        g["y_air"] = g["ch_top"] - 18
        g["x_vent"] = W - 250
        # generator house: line in rises at x_gin to the expander, shaft to the generator, exhaust up
        g["x_gin"] = W - 150
        y_tail = g["y0"] - inp.tail_height * g["s"]
        g["y_gen"] = _clamp(min(y_tail, g["y_air"]) - 94, 82, Hc - 70)
        g["x_exp0"], g["x_exp1"] = W - 130, W - 90      # the wedge: air in at the narrow end
        g["x_gc"] = (g["x_exp0"] + g["x_exp1"]) / 2
        g["slope0"] = g["x_d"] + 34
        g["slope1"] = max(g["x_r"] - 34, g["slope0"] + 12)
        self.g = g

    def y(self, elev):
        return self.g["y0"] - elev * self.g["s"]

    # -------------------------------------------------------------- static --
    def _draw_static(self):
        c, g, inp, res, W, Hc = self.c, self.g, self.inp, self.res, self.W, self.H
        ids = {f for f, _ in res.failures}
        dead = "NO_HEAD" in ids or res.q_water <= 0
        water = T.WATER_DEAD if dead else T.WATER
        c.delete("static")
        yh, yt = self.y(inp.head_height), self.y(inp.tail_height)
        st = ("static",)

        # ground
        pts = [0, yh, g["slope0"], yh, g["slope1"], yt, W, yt, W, Hc, 0, Hc]
        c.create_polygon(pts, fill=T.EARTH, outline="", tags=st)
        y_low = max(yh, yt) + 14
        k = 0
        for yy in range(int(y_low) + 18, Hc, 22):
            k += 1
            c.create_line(0, yy, W, yy, fill=T.EARTH_LINE, dash=(2, 7 + (k % 3) * 2), tags=st)
        c.create_line(0, yh, g["slope0"], yh, g["slope1"], yt, W, yt, fill=T.GRASS, width=2, tags=st)
        rnd = random.Random(7)
        for _ in range(60):  # grass tufts
            x = rnd.uniform(0, W)
            ys = yh if x < g["slope0"] else yt if x > g["slope1"] else \
                yh + (yt - yh) * (x - g["slope0"]) / (g["slope1"] - g["slope0"])
            c.create_line(x, ys, x + rnd.uniform(-2, 2), ys - rnd.uniform(2, 5), fill=T.GRASS, tags=st)

        # the river: water is diverted from it into the headrace and returned at the tailrace
        rp = self._river_pts()
        c.create_line(*rp[0:4], fill=water, width=4, tags=st)
        c.create_line(*rp[4:8], fill=water, width=4, tags=st)
        frac = res.q_bypass / inp.river_flow if inp.river_flow > 0 else 0
        if "DRY_RIVER" in ids:                   # dewatered reach: a dotted dry bed
            c.create_line(*rp[2:6], fill=T.EARTH_LINE, width=3, dash=(2, 4), tags=st)
        if frac > 0.005:
            c.create_line(*rp[2:6], fill=water, width=1 + 3 * min(frac / 0.5, 1), tags=st)
        self._rich(4, yh - 28, ["RIVER ", ("v", U.fmt('flow', inp.river_flow, self.system, 2)), " ▶"], tags=st)
        mx, my = (rp[2] + rp[4]) / 2, (rp[3] + rp[5]) / 2
        self._rich(mx + 10, my - 6, ["bypass ", ("r", U.fmt('flow', res.q_bypass, self.system, 2))], tags=st)

        # headrace pond and tailrace pool
        c.create_rectangle(70, yh, g["x_d"] + 30, yh + 12, fill=water, outline="", tags=st)
        c.create_text(78, yh - 12, text="HEADRACE", anchor="w", fill=T.CYAN, font=T.FONT_SMALL, tags=st)
        x_t = g["x_r"] - 26
        c.create_rectangle(x_t, yt, W, yt + 12, fill=water, outline="", tags=st)
        c.create_text(x_t + 2, yt - 12, text="TAILRACE", anchor="w", fill=T.CYAN, font=T.FONT_SMALL, tags=st)
        c.create_text(x_t + 80, yt - 12, text="BACK TO RIVER →", anchor="w", fill=T.CYAN, font=T.FONT_TINY,
                      tags=st)
        if inp.water_supply > 0:
            self._rich(78, yh + 24, ["diverted ", ("v", f"{inp.diversion * 100:.0f}%")], tags=st)
            self._rich(78, yh + 36, ["= ", ("r", U.fmt('flow', inp.water_supply, self.system, 2))], tags=st)

        # chamber
        c.create_rectangle(g["ch_x0"], g["ch_top"], g["ch_x1"], g["ch_bot"], fill=T.BG,
                           outline=T.GRASS, width=2, tags=st)
        c.create_rectangle(g["ch_x0"] + 2, g["ch_top"] + 2, g["ch_x1"] - 2, g["y0"], fill=T.POCKET,
                           outline="", tags=("static", "pocket"))
        c.create_rectangle(g["ch_x0"] + 2, g["y0"], g["ch_x1"] - 2, g["ch_bot"] - 1, fill=water,
                           outline="", tags=st)
        dims = f"{U.fmt('length_f', inp.chamber_d, self.system)} × {U.fmt('length_f', inp.chamber_len, self.system)}"
        self._rich((g["ch_x0"] + g["ch_x1"]) / 2, g["ch_bot"] + 11, ["SEPARATION CHAMBER ", ("v", dims)],
                   anchor="center", tags=st)

        # downcomer
        xd, wd = g["x_d"], g["w_d"]
        hot = "HIGH_FRICTION" in ids
        wall = T.ORANGE if hot else T.PIPE
        y_mix = self.y(inp.head_height - res.free_fall)
        c.create_rectangle(xd - wd / 2, yh, xd + wd / 2, g["y0"] + 10, fill=T.BG, outline="", tags=st)
        c.create_rectangle(xd - wd / 2, y_mix, xd + wd / 2, g["y0"] + 10, fill=water, outline="", tags=st)
        for sx in (-1, 1):
            c.create_line(xd + sx * wd / 2, yh, xd + sx * wd / 2, g["y0"] + 10, fill=wall, width=2, tags=st)
        self._rich(xd - wd / 2 - 8, (yh + g["y0"]) / 2, angle=90, anchor="center", tags=st, segs=[
            "DOWNCOMER ", ("v", U.fmt('length', inp.head_height, self.system)), " long  Ø ",
            ("v", U.fmt('diameter', inp.downcomer_d, self.system))])
        self._intake_hat(xd, wd, yh, wall, st)

        # riser
        xr, wr = g["x_r"], g["w_r"]
        c.create_rectangle(xr - wr / 2, yt, xr + wr / 2, g["y0"] + 10, fill=water, outline="", tags=st)
        for sx in (-1, 1):
            c.create_line(xr + sx * wr / 2, yt, xr + sx * wr / 2, g["y0"] + 10, fill=wall, width=2, tags=st)
        self._rich(xr - wr / 2 - 8, (yt + g["y0"]) / 2, angle=90, anchor="center", tags=st, segs=[
            "RISER ", ("v", U.fmt('length', inp.tail_height, self.system)), " long  Ø ",
            ("v", U.fmt('diameter', inp.riser_d, self.system))])

        # air line (in), blow-off vent and gauge, then the generator
        xa, ya = g["x_air"], g["y_air"]
        line_col = T.RED if "AIR_LINE_CHOKED" in ids else T.ORANGE if "AIR_LINE_LOSS" in ids else T.AIR
        c.create_line(xa, g["ch_top"], xa, ya, *self._line_in_pts()[2:], fill=line_col, width=3, tags=st)
        self._rich(g["x_gin"] - 6, ya + 12, [
            "AIR LINE ", ("v", U.fmt('length', inp.air_line_len, self.system)), " Ø ",
            ("v", U.fmt('diameter', inp.air_line_d, self.system)), " · carries ",
            ("r", U.fmt('airflow', res.air_delivered, self.system))], anchor="e", tags=st)
        self._generator_symbol(ids, st)
        xv = g["x_vent"]
        yg = min(yt - 44, ya - 44)
        c.create_line(xv, ya, xv, yg + 22, fill=T.PIPE, width=3, tags=st)
        self._gauge(xv, yg, 20, res.p_gauge, st)

        # dimension brackets
        xb = g["x_r"] + wr / 2 + 26
        self._bracket(xb, g["y0"], yt, [("v", U.fmt('length', inp.tail_height, self.system)), " deep → ",
                                        ("r", U.fmt('pressure', res.p_gauge, self.system))], st)
        self._bracket(48, yh, yt, ["fall ", ("r", U.fmt('length', res.head_net, self.system))], st)

        # ruler (elevation above chamber water surface)
        self._ruler(st)

        # banner
        ttl = "RUNNING" if res.running else "FAILED" if res.worst == "FAIL" else "NOT RUNNING"
        col = T.FG if res.running else T.RED
        if res.running and res.worst == "WARN":
            ttl, col = "RUNNING (with problems)", T.ORANGE
        c.create_text(W - 10, 14, text=ttl, anchor="ne", fill=col, font=T.FONT_BIG, tags=st)

    def _line_in_pts(self):
        g = self.g
        return [g["x_air"], g["y_air"], g["x_gin"], g["y_air"], g["x_gin"], g["y_gen"], g["x_exp0"], g["y_gen"]]

    def _exhaust_pts(self):
        g = self.g
        xe = g["x_exp1"] - 6
        return [xe, g["y_gen"] - 15, xe, g["y_gen"] - 34, xe + 10, g["y_gen"] - 40]

    def _wire_pts(self):
        g = self.g
        return [g["x_exp1"], g["y_gen"], self.W - 6, g["y_gen"]]

    def _generator_symbol(self, ids, tags):
        """The generator: one wedge (the expander, with its generator assumed inside). Air line in at the
        narrow end, exhaust line out the top, power wire out the wide end."""
        c, g, res, s = self.c, self.g, self.res, self.system
        gen = res.generator
        yg, x0, x1, xc = g["y_gen"], g["x_exp0"], g["x_exp1"], g["x_gc"]
        on = gen is not None and gen.power_electric > 0
        body = T.FG if on else T.GREY
        c.create_line(*self._exhaust_pts(), fill=T.PIPE, width=3, tags=tags)                           # line out
        c.create_polygon(x0, yg - 7, x1, yg - 17, x1, yg + 17, x0, yg + 7, fill=T.BG, outline=body, width=2,
                         tags=tags)
        c.create_line(*self._wire_pts(), fill=T.YELLOW if on else T.GREY, width=2, tags=tags)            # power out
        bx = self.W - 22
        c.create_line(bx + 3, yg - 14, bx - 3, yg - 6, bx + 3, yg - 6, bx - 3, yg + 2,
                      fill=T.YELLOW if on else T.GREY, width=2, tags=tags)                               # ⚡
        if "AIR_LINE_CHOKED" in ids and not on:
            for sx in (-1, 1):
                c.create_line(x0 - 4, yg - 18 * sx, x1 + 4, yg + 18 * sx, fill=T.RED, width=3, tags=tags)
        if on:
            xe, ye = self._exhaust_pts()[4:6]
            self._rich(xe - 4, yg - 25, ["exhaust ", ("r", U.fmt('temp', gen.t_out_c, s))], tags=tags)
            self._rich(x0 - 6, yg - 22, ["in ", ("r", U.fmt('pressure', gen.p_in - res.p_atm, s)), " ",
                                         ("r", U.fmt('temp', gen.t_in_c, s))], anchor="e", tags=tags)
        self._rich(g["x_gin"] + 8, yg + 30, ["GENERATOR ", ("r", U.fmt('power_e', gen.power_electric if gen else 0.0,
                                                                       s))], size="small", tags=tags)
        self._rich(g["x_gin"] + 8, yg + 44, ["target ", ("v", U.fmt('power_e', self.inp.power_target, s))], tags=tags)

    def _gauge(self, x, y, r, p_gauge, tags):
        c = self.c
        p_disp = U.to_disp("pressure", max(p_gauge, 0), self.system)
        full = 10 ** math.ceil(math.log10(max(p_disp, 1e-3) * 1.25))
        for nice in (0.1, 0.2, 0.25, 0.5, 1.0):
            if p_disp * 1.15 <= full * nice:
                full = full * nice
                break
        c.create_oval(x - r, y - r, x + r, y + r, fill=T.BG, outline=T.AMBER, width=2, tags=tags)
        for i in range(6):
            a = math.radians(225 - 270 * i / 5)
            c.create_line(x + 0.75 * r * math.cos(a), y - 0.75 * r * math.sin(a),
                          x + r * math.cos(a), y - r * math.sin(a), fill=T.AMBER, tags=tags)
        self.g["gauge"] = (x, y, r, p_disp / full if full else 0)
        self._rich(x - r - 6, y, [("r", U.fmt("pressure", p_gauge, self.system))], anchor="e", size="small",
                   tags=tags)

    def _bracket(self, x, y1, y2, segs, tags):
        self.c.create_line(x, y1, x, y2, fill=T.LABEL, arrow="both", arrowshape=(6, 7, 3), tags=tags)
        self._rich(x + 6, (y1 + y2) / 2, segs, size="small", tags=tags)

    # ---- text where values are bold green and their words are yellow ----------
    def _font(self, size, bold):
        key = (size, bold)
        if key not in self._fonts:
            base = {"tiny": T.FONT_TINY, "small": T.FONT_SMALL}[size]
            self._fonts[key] = tkfont.Font(family=base[0], size=base[1], weight="bold" if bold else "normal")
        return self._fonts[key]

    def _rich(self, x, y, segs, anchor="w", angle=0, size="tiny", tags=()):
        """Draw label + value text. segs: plain str = label (yellow);
        ("v", text) = a value the player sets directly: numbers bold GREEN, units/words yellow;
        ("r", text) = a value the model computes: numbers bold YELLOW (only player inputs are green)."""
        pieces = []
        for sg in segs:
            if isinstance(sg, tuple):
                for k, part in enumerate(_NUM.split(sg[1])):
                    if part:
                        pieces.append((part, k % 2 == 1, sg[0] == "v"))
            elif sg:
                pieces.append((sg, False, False))
        widths = [self._font(size, b).measure(t) for t, b, _ in pieces]
        total = sum(widths)
        pos = {"w": 0.0, "e": -total, "center": -total / 2}[anchor]
        dx, dy = (0.0, -1.0) if angle == 90 else (1.0, 0.0)
        for (text, bold, is_input), w in zip(pieces, widths):
            self.c.create_text(x + dx * pos, y + dy * pos, text=text, anchor="w", angle=angle,
                               fill=T.VALUE if bold and is_input else T.LABEL, font=self._font(size, bold), tags=tags)
            pos += w

    def _river_pts(self):
        g, yh, yt = self.g, self.y(self.inp.head_height), self.y(self.inp.tail_height)
        return [0, yh - 2, g["slope0"], yh - 2, g["slope1"], yt - 2, self.W, yt - 2]

    def _intake_hat(self, xd, wd, yh, wall, tags):
        """Downcomer head: bell-mouth under water, a hood above it and air snorkels."""
        c, g = self.c, self.g
        half = wd / 2
        for sx in (-1, 1):   # bell mouth flaring out just under the headrace surface
            c.create_line(xd + sx * half, yh + 16, xd + sx * (half + 9), yh + 4, fill=wall, width=2, tags=tags)
        cap_y = yh - 9
        c.create_line(xd - half - 13, cap_y + 4, xd, cap_y - 3, xd + half + 13, cap_y + 4,
                      fill=wall, width=3, tags=tags)
        for sx in (-1, 1):   # hood legs
            c.create_line(xd + sx * (half + 9), cap_y + 3, xd + sx * (half + 9), yh + 4, fill=wall, tags=tags)
        tubes = [xd - half * 0.6, xd + half * 0.6] if wd < 14 else [xd - half * 0.7, xd, xd + half * 0.7]
        top = cap_y - 16
        for tx in tubes:      # air snorkels: open to the air, piping it into the water stream
            c.create_line(tx, yh + 10, tx, top, fill=T.AIR, width=2, tags=tags)
            c.create_line(tx - 3, top, tx + 3, top, fill=T.AIR, width=2, tags=tags)
        g["tubes"], g["tube_top"] = tubes, top

    # ---- IDENTIFY overlay: numbered badges for the controls -----------------
    def set_ident(self, items):
        self.ident = items
        self._draw_ident()

    def _ident_points(self):
        g, inp = self.g, self.inp
        yh, yt, y0 = self.y(inp.head_height), self.y(inp.tail_height), g["y0"]
        xd, wd, xr, wr = g["x_d"], g["w_d"], g["x_r"], g["w_r"]
        return {
            "downcomer_hi": (xd + wd / 2 + 14, yh + (y0 - yh) * 0.3),
            "downcomer_mid": (xd + wd / 2 + 14, yh + (y0 - yh) * 0.35),
            "downcomer_lo": (xd + wd / 2 + 14, yh + (y0 - yh) * 0.75),
            "riser_hi": (xr + wr / 2 + 12, yt + (y0 - yt) * 0.2),
            "riser_lo": (xr + wr / 2 + 12, yt + (y0 - yt) * 0.8),
            "headrace": (152, yh - 12), "intake": (xd - wd / 2 - 24, yh - 32),
            "chamber_side": (g["ch_x0"] - 14, (g["ch_top"] + g["ch_bot"]) / 2),
            "chamber_top": ((g["ch_x0"] + g["ch_x1"]) / 2 - 30, g["ch_top"] - 12),
            "airline": (g["x_gin"] - 24, g["y_air"] - 14), "generator": (g["x_gc"], g["y_gen"] - 26),
            "tailrace": (g["x_r"] + 40, yt + 22),
            "sky": (self.W / 2, 40), "ruler": (24, yh + 44), "river": (118, yh - 30),
            "bypass": ((g["slope0"] + g["slope1"]) / 2 - 16, (yh + yt) / 2 + 14),
        }

    def _draw_ident(self):
        c = self.c
        c.delete("ident")
        if not self.ident or not self.g:
            return
        pts, used = self._ident_points(), {}
        for num, key, selected in self.ident:
            anchor = IDENT_ANCHOR.get(key)
            if anchor not in pts:
                continue
            x, y = pts[anchor]
            k = used.get(anchor, 0)
            used[anchor] = k + 1
            sx, sy = IDENT_STACK.get(anchor, (0, 22))      # several badges on one spot
            x, y = x + k * sx, y + k * sy
            txt = str(num)
            w = 8 + 7 * len(txt)
            fill = T.VALUE if selected else T.LABEL
            c.create_rectangle(x - w / 2, y - 9, x + w / 2, y + 9, fill=fill, outline=T.BG, width=2,
                               tags=("ident",))
            c.create_text(x, y, text=txt, fill=T.BG, font=T.FONT_SMALL_B, tags=("ident",))
        c.tag_raise("ident")

    def _ruler(self, tags):
        c, g = self.c, self.g
        top = max(self.inp.head_height, self.inp.tail_height)
        top_d = U.to_disp("length", top, self.system)
        step = 10 ** math.floor(math.log10(max(top_d, 1)))
        for m in (1, 2, 5, 10):
            if top_d / (step * m) <= 8:
                step *= m
                break
        v = 0.0
        unit = U.unit("length", self.system)
        while v <= top_d * 1.0001:
            yy = self.y(U.from_disp("length", v, self.system))
            c.create_line(0, yy, 8, yy, fill=T.DIM, tags=tags)
            c.create_text(10, yy, text=f"{v:g}", anchor="w", fill=T.DIM, font=T.FONT_TINY, tags=tags)
            v += step
        c.create_text(4, g["y0"] + 14, text=f"{unit} above chamber", anchor="w", fill=T.DIM,
                      font=T.FONT_TINY, tags=tags)

    # ----------------------------------------------------------- animation --
    def _spawn(self, key, rate, dt):
        self.acc[key] = self.acc.get(key, 0.0) + rate * dt
        n = int(self.acc[key])
        self.acc[key] -= n
        return n

    def _interp(self, key, z):
        prof = self.res.profile
        zs = prof["z"]
        if not zs:
            return 0.0
        i = bisect.bisect_left(zs, z)
        if i <= 0:
            return prof[key][0]
        if i >= len(zs):
            return prof[key][-1]
        z0, z1 = zs[i - 1], zs[i]
        f = (z - z0) / (z1 - z0) if z1 > z0 else 0
        return prof[key][i - 1] + f * (prof[key][i] - prof[key][i - 1])

    def tick(self, dt_real):
        if not self.res:
            return
        dt = dt_real * self.time_scale      # simulated seconds this frame
        dtc = dt * COSMETIC                  # decorative seconds this frame
        self.t += dt
        self.tc += dtc
        self.game_s += dt
        c, g, inp, res = self.c, self.g, self.inp, self.res
        c.delete("dyn")
        ids = {f for f, _ in res.failures}
        H = inp.head_height
        s = g["s"]
        xd, wd = g["x_d"], g["w_d"]
        dyn = ("dyn",)
        flowing = res.q_water > 0 and "NO_HEAD" not in ids

        # ---- downcomer bubbles (normal operation) --------------------------
        if flowing and res.air_in > 0:
            rate = 34 * min(res.air_ratio_eff, 1.5) * s / DENSITY_PX     # constant bubbles per pixel
            for _ in range(self._spawn("bub", rate, dt)):
                self.bubbles.append([res.free_fall, random.uniform(-1, 1), 1])
        d0 = self.prm["bubble_d0"]
        keep = []
        for b in self.bubbles:
            z, xo, direction = b
            if direction > 0:
                ub = max(self._interp("ub", z), 0.05)
                b[0] = z + ub * dt                     # true speed (m/s × simulated s)
                if b[0] >= H:
                    if random.random() < res.carry_under_frac:
                        self.parts.append(dict(kind="riserbub", x=g["x_r"] + xo * (g["w_r"] / 2 - 3),
                                               y=g["y0"], life=99))
                    else:
                        self.parts.append(dict(kind="pop", x=xd + xo * 8, y=g["y0"] - 4, life=0.25))
                    continue
            else:
                b[0] = z - 0.4 * dt                    # stalled air drifting back up
                if b[0] <= res.free_fall:
                    self.parts.append(dict(kind="burp", x=xd + xo * wd / 3, y=self.y(H - res.free_fall),
                                           life=0.5))
                    continue
            keep.append(b)
            yy = self.y(H - b[0])
            db = self._interp("db", b[0]) if direction > 0 else d0
            r = _clamp(1.0 + 2.6 * db / d0, 1, 6)
            if "CAVITATION" in ids and b[0] < H * 0.1:
                r *= 1.8
            xx = xd + xo * (wd / 2 - r - 1)
            c.create_oval(xx - r, yy - r, xx + r, yy + r, outline=T.AIR, tags=dyn)
        self.bubbles = keep[-400:]

        # ---- falling jet above the bubbly column ---------------------------
        if flowing and res.free_fall > 0.01:
            y_top, y_mix = self.y(H), self.y(H - res.free_fall)
            v_jet = math.sqrt(G * res.free_fall)          # mean speed of a jet falling free_fall
            ph = (self.t * v_jet * s) % 14
            yy = y_top + ph
            while yy < y_mix:
                c.create_line(xd, yy, xd, min(yy + 7, y_mix), fill=T.WATER_LIGHT, width=2, tags=dyn)
                yy += 14
            for _ in range(2):
                sx = xd + random.uniform(-wd / 2 + 2, wd / 2 - 2)
                c.create_line(sx, y_mix, sx + random.uniform(-2, 2), y_mix - random.uniform(2, 7),
                              fill=T.AIR, tags=dyn)

        # ---- riser flow, tailrace stream -----------------------------------
        if flowing:
            yt = self.y(inp.tail_height)
            xr = g["x_r"]
            yy = g["y0"] + 8 - (self.t * res.v_riser * s) % 18
            while yy > yt:
                c.create_line(xr, yy, xr, yy - 6, fill=T.WATER_LIGHT, tags=dyn)
                yy -= 18
            sp2 = 25 + 20 * math.log10(1 + res.q_water * 100)
            xx = xr + 10 + (self.tc * sp2) % 30
            while xx < self.W:
                c.create_line(xx, yt + 5, xx + 8, yt + 5, fill=T.WATER_LIGHT, tags=dyn)
                xx += 30

        # ---- air line puffs, generator exhaust and power ------------------
        gen = res.generator
        if res.air_delivered > 0:
            cfm = U.to_disp("airflow", res.air_delivered, "imperial")
            spacing = _clamp(70 - 14 * math.log10(1 + cfm), 14, 70)
            sputter = "AIR_STARVED" in ids and (self.tc % 1.2) < 0.5
            choked = "AIR_LINE_CHOKED" in ids
            if not sputter:
                pts = self._line_in_pts()
                if choked:                     # air backs up: puffs only creep along the first stretch
                    pts = pts[:4]
                for x, y in self._points_along(pts, self.tc * (25 if choked else 120), spacing):
                    c.create_oval(x - 3, y - 3, x + 3, y + 3, fill=T.AIR, outline="", tags=dyn)
        if gen is not None and gen.power_electric > 0:
            self._dashes_along(self._wire_pts(), self.tc * 90, 12, 5, T.WHITE, 2)
            for _ in range(self._spawn("exhaust", 5, dtc)):
                xe, ye = self._exhaust_pts()[4:6]
                self.parts.append(dict(kind="exh", x=xe, y=ye, life=0.6))
            self.energy_j += gen.power_electric * dt          # simulated seconds: ×1 = real time
        mwh = self.energy_j / 3.6e9
        self._rich(g["x_gin"] + 8, g["y_gen"] + 57, [("r", f"{mwh:,.{4 if mwh < 1 else 2}f} MWh"), " produced"],
                   tags=dyn)

        # ---- gauge needle --------------------------------------------------
        gx, gy, gr, frac = g["gauge"]
        wob = math.sin(self.tc * 23) * 0.02 if res.worst == "WARN" else 0
        a = math.radians(225 - 270 * _clamp(frac + wob, 0, 1))
        c.create_line(gx, gy, gx + 0.8 * gr * math.cos(a), gy - 0.8 * gr * math.sin(a),
                      fill=T.RED, width=2, tags=dyn)

        # ---- river ripples, air drawn into the snorkels ---------------------
        yh, yt = self.y(H), self.y(inp.tail_height)
        if yh < yt - 1:
            rp = self._river_pts()
            wet = res.q_bypass > 0.005 * max(inp.river_flow, 1e-9)
            for seg in (rp[0:4], rp[2:6], rp[4:8]) if wet else (rp[0:4], rp[4:8]):
                self._dashes_along(seg, self.tc * 30, 26, 7, T.WATER_LIGHT, 1)
        if flowing and res.air_in > 0 and "tubes" in g:
            for tx in g["tubes"]:
                yy = g["tube_top"] + (self.tc * 40) % 9
                while yy < yh + 8:
                    c.create_line(tx, yy, tx, yy + 2, fill=T.BG, tags=dyn)
                    yy += 9

        # time readout + game clock (elapsed game hours)
        sc = self.time_scale
        tid = c.create_text(8, 12, text=f"TIME ×{sc:g}" + ("  (real time)" if sc == 1 else ""), anchor="w",
                            fill=T.LABEL, font=T.FONT_SMALL_B, tags=dyn)
        self._rich(c.bbox(tid)[2] + 4, 12, ["· ", ("r", game_clock(self.game_s)), " elapsed"], size="small", tags=dyn)

        self._animate_failures(ids, dtc)
        self._update_parts(dtc, dt)

    @staticmethod
    def _points_along(pts, offset, spacing):
        """Evenly spaced points along a polyline, moving with offset (flow = point order)."""
        segs, total = [], 0.0
        for i in range(0, len(pts) - 2, 2):
            x0, y0, x1, y1 = pts[i:i + 4]
            L = math.hypot(x1 - x0, y1 - y0)
            segs.append((x0, y0, x1, y1, total, L))
            total += L
        out, d, k = [], offset % spacing, 0
        while d < total:
            while k < len(segs) - 1 and segs[k][4] + segs[k][5] < d:
                k += 1
            x0, y0, x1, y1, start, L = segs[k]
            f = (d - start) / L if L else 0
            out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
            d += spacing
        return out

    def _dashes_along(self, pts, offset, spacing, length, col, width):
        """Moving dashes along a polyline (flow direction = point order)."""
        segs, total = [], 0.0
        for i in range(0, len(pts) - 2, 2):
            x0, y0, x1, y1 = pts[i:i + 4]
            L = math.hypot(x1 - x0, y1 - y0)
            segs.append((x0, y0, x1, y1, total, L))
            total += L
        d = offset % spacing
        k = 0
        while d < total:
            while k < len(segs) and segs[k][4] + segs[k][5] < d:
                k += 1
            if k >= len(segs):
                break
            x0, y0, x1, y1, start, L = segs[k]
            f0 = (d - start) / L if L else 0
            f1 = min((d + length - start) / L, 1) if L else 0
            self.c.create_line(x0 + (x1 - x0) * f0, y0 + (y1 - y0) * f0, x0 + (x1 - x0) * f1,
                               y0 + (y1 - y0) * f1, fill=col, width=width, tags=("dyn",))
            d += spacing

    def _animate_failures(self, ids, dt):
        """Dispatch each active failure mode to its animation (FAILURE_FX registry)."""
        res, g = self.res, self.g
        if res.dissolved_frac > 0 and res.q_water > 0:      # background fizz (stronger when FIZZY_TAILRACE)
            rate = 40 * res.dissolved_frac * (2.5 if "FIZZY_TAILRACE" in ids else 1)
            yt = self.y(self.inp.tail_height)
            for _ in range(self._spawn("fizz", rate, dt)):
                self.parts.append(dict(kind="fizz", x=random.uniform(g["x_r"] - 20, self.W - 10),
                                       y=yt + random.uniform(2, 10), life=random.uniform(0.4, 0.9)))
        for name in sorted({FAILURE_FX[i] for i in ids if i in FAILURE_FX}):
            getattr(self, name)(ids, dt)

    # ---- one method per animation; customise here ---------------------------
    def _fx_stall(self, ids, dt):
        """BUBBLE_STALL / AIR_BOUND: bubbles try to go down, fail, and rise back out."""
        H, res = self.inp.head_height, self.res
        for _ in range(self._spawn("stall", 14 * min(max(self.inp.air_ratio, 0.2), 1.5), dt)):
            top = res.free_fall
            self.bubbles.append([top + (H - top) * random.uniform(0.0, 0.25), random.uniform(-1, 1), -1])

    def _fx_reject(self, ids, dt):
        """AIR_REJECTED / INLET_CHOKE: excess air burps back out of the intake."""
        g, res = self.g, self.res
        yh = self.y(self.inp.head_height)
        rej = 1 - res.air_ratio_eff / max(res.air_ratio_req, 1e-9)
        for _ in range(self._spawn("rej", 30 * _clamp(rej, 0.05, 1), dt)):
            self.parts.append(dict(kind="burp", x=g["x_d"] + random.uniform(-g["w_d"] / 3, g["w_d"] / 3),
                                   y=yh, life=0.6))

    def _fx_spill(self, ids, dt):
        """SPILLWAY: the unused water pours over the headrace and back down the river."""
        g, yh = self.g, self.y(self.inp.head_height)
        pts = self._river_pts()[2:]
        pts[1] = pts[1] - 1
        self._dashes_along(pts, self.tc * 70, 14, 9, T.WATER_LIGHT, 3)
        self.c.create_text(g["slope0"] + 6, yh - 14, text="SPILL", anchor="w", fill=T.WATER_LIGHT,
                           font=T.FONT_TINY, tags=("dyn",))

    def _fx_blowoff(self, ids, dt):
        """BLOW_OFF: geyser at the blow-off vent, proportional to vented air."""
        res = self.res
        if res.air_produced <= 0:
            return
        frac = res.air_blowoff / res.air_produced
        gx, gy, gr, _ = self.g["gauge"]
        for _ in range(self._spawn("geyser", 10 + 60 * frac, dt)):
            self.parts.append(dict(kind="spray", x=gx + gr + 2, y=gy, vx=random.uniform(20, 70),
                                   vy=random.uniform(-110, -40), life=1.2))

    def _fx_starved(self, ids, dt):
        """AIR_STARVED: air pocket flashes red (air line sputter is in tick)."""
        g = self.g
        if (self.tc % 0.6) < 0.3:
            self.c.create_rectangle(g["ch_x0"] + 2, g["ch_top"] + 2, g["ch_x1"] - 2, g["y0"],
                                    outline=T.RED, width=2, tags=("dyn",))

    def _fx_ice(self, ids, dt):
        """ICE: ice crystals on the headrace."""
        yh, rnd = self.y(self.inp.head_height), random.Random(3)
        for _ in range(14):
            self.c.create_text(rnd.uniform(72, self.g["x_d"] + 28), yh + 6, text="*", fill=T.WHITE,
                               font=T.FONT_SMALL, tags=("dyn",))

    def _fx_warm(self, ids, dt):
        """WARM_WATER: faint steam over both ponds."""
        yh, yt = self.y(self.inp.head_height), self.y(self.inp.tail_height)
        for x0, ys in ((110, yh), (self.g["x_r"] + 60, yt)):
            self.c.create_text(x0, ys - 6 - (self.tc * 12) % 18, text="~", fill=T.GREY, font=T.FONT_SMALL,
                               tags=("dyn",))

    def _fx_cavitation(self, ids, dt):
        """CAVITATION: intake flickers."""
        g, yh = self.g, self.y(self.inp.head_height)
        if (self.tc % 0.3) < 0.15:
            self.c.create_line(g["x_d"] - g["w_d"] / 2, yh + 2, g["x_d"] + g["w_d"] / 2, yh + 2,
                               fill=T.WHITE, width=2, tags=("dyn",))

    def _fx_no_head(self, ids, dt):
        """NO_HEAD: still water label."""
        g, yh = self.g, self.y(self.inp.head_height)
        self.c.create_text((g["x_d"] + g["x_r"]) / 2, (yh + g["y0"]) / 2, text="still water…",
                           fill=T.WATER_DEAD, font=T.FONT_SMALL, tags=("dyn",))

    def _fx_drips(self, ids, dt):
        """LINE_CONDENSATE: water drips off the cold air line (white = ice below freezing)."""
        g = self.g
        col = T.WHITE if self.inp.air_temp < 0 else T.WATER_LIGHT
        for _ in range(self._spawn("drip", 6, dt)):
            self.parts.append(dict(kind="drip", x=random.uniform(g["x_air"] + 10, g["x_gin"] - 4),
                                   y=g["y_air"] + 3, col=col, life=0.8))

    def _fx_frost(self, ids, dt):
        """EXPANDER_FROST: frost flakes out of the exhaust; the expander frosts white."""
        g = self.g
        xe, ye = self._exhaust_pts()[4:6]
        for _ in range(self._spawn("frost", 10, dt)):
            self.parts.append(dict(kind="flake", x=xe + random.uniform(-2, 2), y=ye, vx=random.uniform(10, 30),
                                   life=1.0))
        yg = g["y_gen"]
        self.c.create_line(g["x_exp1"], yg - 17, g["x_exp1"], yg + 17, fill=T.WHITE, width=2, tags=("dyn",))

    def _update_parts(self, dt, dt_sim):
        c, g = self.c, self.g
        s = g["s"]
        dyn = ("dyn",)
        yt = self.y(self.inp.tail_height)
        keep = []
        for p in self.parts:
            p["life"] -= dt
            k = p["kind"]
            if k == "pop":
                r = 2 + (0.25 - p["life"]) * 20
                c.create_oval(p["x"] - r, p["y"] - r / 2, p["x"] + r, p["y"] + r / 2, outline=T.AIR, tags=dyn)
            elif k == "burp":
                p["y"] -= 50 * dt
                p["x"] += random.uniform(-1, 1)
                c.create_oval(p["x"] - 3, p["y"] - 3, p["x"] + 3, p["y"] + 3, outline=p.get("col", T.YELLOW),
                              tags=dyn)
            elif k == "riserbub":
                p["y"] -= (self.res.v_riser + self.prm["v_gj"]) * s * dt_sim
                if p["y"] <= yt:
                    p["life"] = 0
                    self.parts.append(dict(kind="pop", x=p["x"], y=yt - 2, life=0.25))
                c.create_oval(p["x"] - 2.5, p["y"] - 2.5, p["x"] + 2.5, p["y"] + 2.5, outline=T.ORANGE, tags=dyn)
            elif k == "spray":
                p["vy"] += 160 * dt
                p["x"] += p["vx"] * dt
                p["y"] += p["vy"] * dt
                c.create_oval(p["x"] - 1.5, p["y"] - 1.5, p["x"] + 1.5, p["y"] + 1.5, fill=T.AIR,
                              outline="", tags=dyn)
            elif k == "drip":
                p["y"] += 30 * dt
                c.create_line(p["x"], p["y"], p["x"], p["y"] + 3, fill=p["col"], width=2, tags=dyn)
            elif k == "exh":                       # expanded air is cold and dense: it drifts out and sinks
                p["x"] += 30 * dt
                p["y"] += 3 * dt
                c.create_oval(p["x"] - 3, p["y"] - 3, p["x"] + 3, p["y"] + 3, outline=T.GREY, tags=dyn)
            elif k == "flake":
                p["y"] += 4 * dt
                p["x"] += p["vx"] * dt
                c.create_text(p["x"], p["y"], text="*", fill=T.WHITE, font=T.FONT_TINY, tags=dyn)
            elif k == "fizz":
                p["y"] -= 22 * dt
                c.create_oval(p["x"] - 1, p["y"] - 1, p["x"] + 1, p["y"] + 1, fill=T.AIR, outline="", tags=dyn)
            if p["life"] > 0:
                keep.append(p)
        self.parts = keep[-600:]
