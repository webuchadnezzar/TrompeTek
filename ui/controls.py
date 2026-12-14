"""The adjustable variables shown in the menu, and how +/- steps them."""
import math
from dataclasses import dataclass

from physics import ASSUMPTIONS
from physics.model import INPUT_SPECS
from physics import units as U


@dataclass
class Control:
    target: str          # "input" or "param"
    key: str
    label: str
    kind: str
    lo: float            # SI
    hi: float            # SI
    step_imp: float | None = None   # display-unit step (linear)
    step_met: float | None = None
    step_si: float | None = None    # SI step (assumption params)
    ladder: bool = False            # 1-1.2-1.5-2-2.5-3-4-5-6-7-8-9 steps (wide ranges)
    choices: tuple | None = None    # fixed SI values to cycle through


def _from_spec(sp):
    return Control("input", sp.key, sp.label, sp.kind, sp.lo, sp.hi, sp.step_imp, sp.step_met, ladder=sp.ladder)


# Ranges and steps come from physics.model.INPUT_SPECS (single source of truth).
# The air line and generator get their own section: its inputs, then its tunable assumptions.
GEN_INPUT_KEYS = ("power_target", "air_line_len", "air_line_d")
GEN_PARAM_KEYS = ("line_U", "line_K", "expander_eff", "generator_eff", "electrical_eff", "gen_duration")
MAIN = [_from_spec(sp) for sp in INPUT_SPECS if sp.page == "main" and sp.key not in GEN_INPUT_KEYS]
# Site conditions the designer doesn't choose: weather, water and the river's own needs.
ENV_PARAM_KEYS = ("inlet_sat", "min_bypass")


def _from_assumption(a):
    return Control("param", a.key, a.label, a.kind, a.lo, a.hi, step_si=a.step, choices=a.choices)


ENVIRONMENT = [_from_spec(sp) for sp in INPUT_SPECS if sp.page == "env"] + [
    _from_assumption(a) for k in ENV_PARAM_KEYS for a in ASSUMPTIONS if a.key == k]


GENERATOR = [_from_spec(sp) for k in GEN_INPUT_KEYS for sp in INPUT_SPECS if sp.key == k] + [
    _from_assumption(a) for k in GEN_PARAM_KEYS for a in ASSUMPTIONS if a.key == k]


def advanced():
    """The model's tunable assumptions (everything adjustable not in the environment or generator section)."""
    return [_from_assumption(a) for a in ASSUMPTIONS
            if a.adjustable and a.key not in ENV_PARAM_KEYS + GEN_PARAM_KEYS]


@dataclass
class Action:
    """A panel row that opens something (ENTER, click or ◀ ▶) instead of holding a value."""
    key: str
    label: str
    hint: str = "open"


# Tools rather than settings. The app maps each key to what it opens.
OTHER = [Action("library", "Trompe Library", "real trompes")]


def get(ctrl, inputs, params):
    return getattr(inputs, ctrl.key) if ctrl.target == "input" else params[ctrl.key]


def put(ctrl, inputs, params, value):
    value = min(max(value, ctrl.lo), ctrl.hi)
    if ctrl.target == "input":
        setattr(inputs, ctrl.key, value)
    else:
        params[ctrl.key] = value


_MANT = (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 9)


def _ladder_step(d, direction):
    if d <= 0:
        return 1.0 if direction > 0 else 0.0
    e = math.floor(math.log10(d))
    vals = [m * 10 ** k for k in (e - 1, e, e + 1) for m in _MANT]
    if direction > 0:
        return min(v for v in vals if v > d * (1 + 1e-9))
    lower = [v for v in vals if v < d * (1 - 1e-9)]
    return max(lower) if lower else 0.0


def nudge(ctrl, inputs, params, direction, big, system):
    v = get(ctrl, inputs, params)
    times = 10 if big else 1
    if ctrl.choices:
        ch = ctrl.choices
        i = min(range(len(ch)), key=lambda k: abs(ch[k] - v))
        put(ctrl, inputs, params, ch[min(max(i + direction, 0), len(ch) - 1)])
        return
    if ctrl.step_si is not None:
        st = ctrl.step_si
        nv = round(v / st) * st + direction * st * times
        put(ctrl, inputs, params, round(nv, 9))
        return
    d = U.to_disp(ctrl.kind, v, system)
    if ctrl.ladder:
        for _ in range(5 if big else 1):
            d = _ladder_step(d, direction)
    else:
        st = ctrl.step_imp if system == "imperial" else ctrl.step_met
        d = round(round(d / st) * st + direction * st * times, 6)
    put(ctrl, inputs, params, U.from_disp(ctrl.kind, d, system))


def show(ctrl, inputs, params, system):
    v = get(ctrl, inputs, params)
    if ctrl.kind == "ratio":
        return f"{v:.2f}"
    if ctrl.kind in ("flow", "airflow", "power_e"):
        d = U.to_disp(ctrl.kind, v, system)
        dec = 0 if d >= 100 else (1 if d >= 10 else (2 if d >= 0.1 else 3))
        return U.fmt(ctrl.kind, v, system, dec)
    return U.fmt(ctrl.kind, v, system)
