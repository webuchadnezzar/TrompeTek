"""Inputs and Results. Everything SI (m, m³/s, Pa, W, s); temperatures in °C.

INPUT_SPECS is the single source of truth for every player input: label, display
kind, valid range and menu step. The UI, presets, save files and the solver all
read it, so a range is never defined twice.
"""
import math
from dataclasses import dataclass, field, fields, replace

from .units import FT, IN, CFS, CFM

MODEL_VERSION = "0.7"       # bump when physics changes results (0.7: self-inducting intake, mixing-head loss)
SCHEMA_VERSION = 3          # bump when the saved Inputs layout changes (3: power_target replaces air_demand)


@dataclass
class Inputs:
    head_height: float = 245 * FT     # headrace surface above chamber water surface
    tail_height: float = 190 * FT     # tailrace surface above chamber water surface
    river_flow: float = 5.0 * CFS     # the river the water is diverted from
    diversion: float = 0.20           # share of the river diverted to the trompe
    downcomer_d: float = 7 * IN
    riser_d: float = 9 * IN
    air_ratio: float = 1.00           # most free air : water the intake lets in (fed exactly if not self-inducting)
    chamber_d: float = 3.5 * FT
    chamber_len: float = 10 * FT
    power_target: float = 800.0       # W electrical the generator should make (0.8 kW)
    water_temp: float = 10.0          # °C
    air_temp: float = 10.0            # °C
    air_rh: float = 0.60              # relative humidity of the intake air
    altitude: float = 0.0             # m
    baro_offset: float = 0.0          # Pa, weather: barometric pressure above/below the standard atmosphere
    air_line_len: float = 300 * FT    # air line, chamber to generator
    air_line_d: float = 1 * IN

    @property
    def water_supply(self) -> float:
        """Water offered to the headrace = river flow × diversion."""
        return self.river_flow * self.diversion


@dataclass(frozen=True)
class Spec:
    key: str
    label: str
    kind: str                 # display kind, see units.py
    lo: float                 # SI
    hi: float                 # SI
    page: str = "main"        # "main" or "env"
    step_imp: float | None = None   # menu step in display units
    step_met: float | None = None
    ladder: bool = False            # 1-1.2-1.5-2-… steps for wide ranges


INPUT_SPECS = [
    Spec("head_height", "Downcomer length", "length", 3.0, 150.0, "main", 5, 1),
    Spec("tail_height", "Riser length", "length", 0.0, 150.0, "main", 5, 1),
    Spec("river_flow", "River flow", "flow", 0.001, 1000.0, "main", ladder=True),
    Spec("diversion", "Diverted to trompe", "percent", 0.0, 1.0, "main", 1, 1),
    Spec("downcomer_d", "Downcomer diameter", "diameter", 0.02, 3.0, "main", 0.5, 1),
    Spec("riser_d", "Riser diameter", "diameter", 0.02, 3.0, "main", 0.5, 1),
    Spec("air_ratio", "Air intake limit (% of water)", "percent", 0.0, 2.0, "main", 1, 1),
    Spec("chamber_d", "Chamber diameter", "length_f", 0.2, 20.0, "main", 0.5, 0.1),
    Spec("chamber_len", "Chamber length", "length_f", 0.3, 300.0, "main", 1, 0.25),
    Spec("power_target", "Power target", "power_e", 0.0, 1e7, "main", ladder=True),
    Spec("air_line_len", "Air line length", "length", 0.0, 50000.0, "main", ladder=True),
    Spec("air_line_d", "Air line diameter", "diameter", 0.005, 1.0, "main", 0.25, 0.5),
    Spec("altitude", "Site altitude", "length", 0.0, 4000.0, "env", 250, 100),
    Spec("baro_offset", "Weather (barometer ±)", "baro", -6000.0, 6000.0, "env", 0.1, 5),
    Spec("air_temp", "Air temperature", "temp", -30.0, 45.0, "env", 1, 0.5),
    Spec("air_rh", "Air humidity (RH)", "percent", 0.0, 1.0, "env", 5, 5),
    Spec("water_temp", "Water temp (incoming)", "temp", 0.1, 40.0, "env", 1, 0.5),
]
SPEC = {s.key: s for s in INPUT_SPECS}
assert set(SPEC) == {f.name for f in fields(Inputs)}, "every input needs exactly one Spec"


DEFAULT_INPUTS = Inputs()


class SaveError(ValueError):
    """A save file that can't be read as a TrompeTek design."""


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _number(v):
    """float(v) if v is a finite number (or a numeric string), else None."""
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def sanitize(inp: Inputs):
    """Clamp to valid ranges. Returns (clean copy, notes about anything clamped)."""
    notes, changes = [], {}
    for s in INPUT_SPECS:
        v = getattr(inp, s.key)
        if not _is_number(v):                  # NaN, inf or not a number: min/max would let NaN through
            changes[s.key] = getattr(DEFAULT_INPUTS, s.key)
            notes.append(f"{s.label} was not a valid number; reset to its default.")
            continue
        cv = min(max(v, s.lo), s.hi)
        if cv != v:
            changes[s.key] = cv
            notes.append(f"{s.label} clamped to its valid range.")
    return (replace(inp, **changes) if changes else inp), notes


def to_dict(inp: Inputs, params: dict) -> dict:
    """Serialise a design (SI values) for save files and presets."""
    return {"schema": SCHEMA_VERSION, "model": MODEL_VERSION,
            "inputs": {f.name: getattr(inp, f.name) for f in fields(Inputs)},
            "params": dict(params)}


OLD_DEFAULTS_0_6 = {"alpha_max": 0.40, "k_L": 4.0e-4}     # assumption defaults changed in model 0.7


def _older(v, than):
    try:
        return tuple(int(x) for x in str(v).split(".")) < tuple(int(x) for x in than.split("."))
    except ValueError:
        return True


def from_dict(d: dict, notes: list | None = None):
    """Inverse of to_dict. Unknown keys are ignored, missing ones take defaults.

    Save files can be hand-edited or damaged, so nothing in them is trusted: a value that
    isn't a finite number takes its default, inputs are clamped to INPUT_SPECS and the
    model's assumptions to their own ranges (fixed assumptions always take their default).
    Anything changed is described in `notes` if a list is given. Raises SaveError if the
    file isn't a design at all.
    """
    from .assumptions import default_params, BY_KEY
    notes = [] if notes is None else notes
    if not isinstance(d, dict):
        raise SaveError("not a TrompeTek save (expected a JSON object)")
    raw, raw_params = d.get("inputs", {}), d.get("params", {})
    if not isinstance(raw, dict) or not isinstance(raw_params, dict):
        raise SaveError("not a TrompeTek save (inputs and params must be objects)")
    known = {f.name for f in fields(Inputs)}
    raw = dict(raw)
    if "water_supply" in raw and "river_flow" not in raw:      # schema 1 saves: keep the same supply
        supply = _number(raw["water_supply"])
        if supply is not None:
            div = Inputs.diversion
            raw["diversion"], raw["river_flow"] = div, supply / div
    vals = {}
    for k, v in raw.items():
        if k not in known:
            continue
        f = _number(v)
        if f is None:
            notes.append(f"{SPEC[k].label}: {v!r} is not a number; using the default.")
        else:
            vals[k] = f
    inp, clamp_notes = sanitize(Inputs(**vals))
    notes.extend(clamp_notes)

    base = default_params()
    saved = {}
    for k, v in raw_params.items():
        if k not in base:
            continue
        a, f = BY_KEY[k], _number(v)
        if f is None:
            notes.append(f"{a.label}: {v!r} is not a number; using the default.")
        elif not a.adjustable:
            continue                                   # fixed in the model; a save can't change it
        elif a.choices:
            if any(abs(f - c) < 1e-9 for c in a.choices):
                saved[k] = f
            else:
                notes.append(f"{a.label}: {f:g} is not one of its settings; using the default.")
        else:
            cf = min(max(f, a.lo), a.hi)
            if cf != f:
                notes.append(f"{a.label} clamped to its valid range.")
            saved[k] = cf
    if _older(d.get("model", "0"), "0.7"):       # recalibrated in 0.7: untouched old defaults take the new ones
        for k, old in OLD_DEFAULTS_0_6.items():
            if k in saved and abs(saved[k] - old) < 1e-12:
                del saved[k]
    return inp, {**base, **saved}


@dataclass
class Results:
    model_version: str = MODEL_VERSION
    input_notes: list = field(default_factory=list)  # inputs clamped by sanitize()
    capped: list = field(default_factory=list)      # results capped at physical limits (MODEL_LIMIT)
    residual: float = 0.0           # pressure-balance closure of the reported solution (fraction of gauge)
    failures: list = field(default_factory=list)   # [(mode_id, detail)]
    worst: str = ""                                # FAIL / WARN / INFO / ""
    running: bool = False
    solve_ms: float = 0.0

    head_net: float = 0.0
    p_atm: float = 101325.0
    p_chamber: float = 101325.0
    p_gauge: float = 0.0
    p_inlet: float = 101325.0

    q_supply: float = 0.0
    q_water: float = 0.0
    q_overflow: float = 0.0
    q_river: float = 0.0            # river flow upstream of the intake
    q_bypass: float = 0.0           # left in the river between intake and tailrace (incl. spill)
    q_stall: float = 0.0
    free_fall: float = 0.0          # m of free fall inside downcomer

    air_ratio_req: float = 0.0
    air_ratio_eff: float = 0.0      # actually swallowed (free air : water)
    air_in: float = 0.0             # m³/s free air swallowed
    air_produced: float = 0.0       # m³/s free air into the pocket
    air_delivered: float = 0.0
    std_factor: float = 1.0         # scfm per cfm of free air (dry basis, see assumption std_temp)
    air_produced_std: float = 0.0   # m³/s standard air
    air_delivered_std: float = 0.0
    air_blowoff: float = 0.0
    air_deficit: float = 0.0
    dissolved_frac: float = 0.0
    carry_under_frac: float = 0.0
    o2_frac: float = 0.2095

    efficiency: float = 0.0
    efficiency_gross: float = 0.0   # as if none of the air dissolved (how old tests reported it)
    mixhead_loss: float = 0.0       # m of head lost at the mixing head
    power_water: float = 0.0
    power_air: float = 0.0
    power_fric_down: float = 0.0
    power_fric_riser: float = 0.0
    power_minor: float = 0.0
    power_freefall: float = 0.0
    power_mixhead: float = 0.0      # W lost at the mixing head (assumption mixhead_loss)
    power_dissolved: float = 0.0
    power_separation: float = 0.0
    power_other: float = 0.0
    electric_equiv: float = 0.0
    generator: object = None        # generator.GeneratorEstimate for the delivered air, or None
    gen_note: str = ""              # why there is no generator estimate
    airline: object = None          # airline.LineResult: chamber -> generator
    power_target: float = 0.0       # W asked for
    air_demand: float = 0.0         # m³/s free air the generator needs for the power target
    power_line_max: float | None = None   # W, most the air line can deliver (set when it limits the target)
    gen_exhaust_dew: float | None = None   # °C, dew point of the expander exhaust (frost check)

    v_water_down: float = 0.0
    v_mix_top: float = 0.0
    v_bubble_top: float = 0.0
    v_bubble_bottom: float = 0.0
    void_top: float = 0.0
    v_riser: float = 0.0
    transit_time: float = 0.0

    dew_point_pressure: float = 0.0  # °C, dew point at chamber pressure (= water temp: saturated)
    dew_point_atm: float = 0.0       # °C, same air expanded to site atmosphere
    rh_expanded: float = 0.0         # RH of delivered air expanded to site atmosphere at air temp
    moisture_removed: float = 0.0    # kg/s water vapour taken out of the intake air (negative = picked up)
    storage_free: float = 0.0       # m³ free air stored in the pocket
    drain_time: float | None = None

    # downcomer profile (z = depth below headrace surface, m)
    profile: dict = field(default_factory=lambda: {"z": [], "P": [], "alpha": [], "db": [], "ub": []})
