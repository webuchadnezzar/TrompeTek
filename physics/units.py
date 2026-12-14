"""Unit conversion. The model is SI throughout; only display is converted."""

FT = 0.3048
IN = 0.0254
CFS = FT ** 3
CFM = FT ** 3 / 60.0
PSI = 6894.757293168
HP = 745.699872
GAL = 3.785411784e-3          # US gallon, m³
P_STD = 101325.0              # standard-air pressure (14.696 psia) for scfm

SYSTEMS = ("imperial", "metric")

# kind -> system -> (unit label, factor SI->display, decimals)
_KINDS = {
    "length":   {"imperial": ("ft", 1 / FT, 0),      "metric": ("m", 1.0, 1)},
    "length_f": {"imperial": ("ft", 1 / FT, 1),      "metric": ("m", 1.0, 2)},
    "diameter": {"imperial": ("in", 1 / IN, 1),      "metric": ("cm", 100.0, 1)},
    "flow":     {"imperial": ("cfs", 1 / CFS, 2),    "metric": ("L/s", 1000.0, 1)},
    "airflow":  {"imperial": ("cfm", 1 / CFM, 0),    "metric": ("m³/min", 60.0, 2)},
    "airflow_std": {"imperial": ("scfm", 1 / CFM, 0), "metric": ("Sm³/min", 60.0, 2)},
    "liquid_day": {"imperial": ("gal/day", 86400 / GAL, 1), "metric": ("L/day", 86400 * 1000.0, 1)},
    "baro":     {"imperial": ("inHg", 1 / 3386.389, 2), "metric": ("hPa", 0.01, 0)},
    "pressure": {"imperial": ("psig", 1 / PSI, 1),   "metric": ("bar g", 1e-5, 2)},
    "dpressure": {"imperial": ("psi", 1 / PSI, 1),  "metric": ("kPa", 1e-3, 1)},   # a pressure difference
    "pressure_abs": {"imperial": ("psia", 1 / PSI, 1), "metric": ("bar a", 1e-5, 2)},
    "velocity": {"imperial": ("ft/s", 1 / FT, 2),    "metric": ("m/s", 1.0, 2)},
    "power":    {"imperial": ("hp", 1 / HP, 1),      "metric": ("kW", 1e-3, 1)},
    "volume":   {"imperial": ("ft³", 1 / FT ** 3, 0), "metric": ("m³", 1.0, 1)},
    "mm":       {"imperial": ("mm", 1000.0, 1),      "metric": ("mm", 1000.0, 1)},
    "rough":    {"imperial": ("mm", 1000.0, 3),      "metric": ("mm", 1000.0, 3)},
    "kl":       {"imperial": ("mm/s", 1000.0, 2),    "metric": ("mm/s", 1000.0, 2)},
    "ratio":    {"imperial": ("", 1.0, 2),           "metric": ("", 1.0, 2)},
    "onoff":    {"imperial": ("", 1.0, 0),           "metric": ("", 1.0, 0)},   # shown as ON / OFF
    "percent":  {"imperial": ("%", 100.0, 0),        "metric": ("%", 100.0, 0)},
    "minutes":  {"imperial": ("min", 1 / 60.0, 1),   "metric": ("min", 1 / 60.0, 1)},
    "seconds":  {"imperial": ("s", 1.0, 0),          "metric": ("s", 1.0, 0)},
    "hours":    {"imperial": ("h", 1 / 3600.0, 0),   "metric": ("h", 1 / 3600.0, 0)},
    "power_e":  {"imperial": ("kW", 1e-3, 2),        "metric": ("kW", 1e-3, 2)},   # electrical power: kW everywhere
    "energy":   {"imperial": ("kWh", 1 / 3.6e6, 1),  "metric": ("kWh", 1 / 3.6e6, 1)},
    "htc":      {"imperial": ("W/m²K", 1.0, 1),      "metric": ("W/m²K", 1.0, 1)},
    "mass_flow": {"imperial": ("lb/min", 60 / 0.45359237, 2), "metric": ("kg/min", 60.0, 2)},
}


def unit(kind, system):
    if kind == "temp":
        return "°F" if system == "imperial" else "°C"
    return _KINDS[kind][system][0]


def decimals(kind, system):
    if kind == "temp":
        return 0 if system == "imperial" else 1
    return _KINDS[kind][system][2]


def to_disp(kind, v, system):
    """SI value -> display value. Temperatures are stored in °C."""
    if kind == "temp":
        return v * 9 / 5 + 32 if system == "imperial" else v
    return v * _KINDS[kind][system][1]


def from_disp(kind, d, system):
    if kind == "temp":
        return (d - 32) * 5 / 9 if system == "imperial" else d
    return d / _KINDS[kind][system][1]


def fmt(kind, v, system, dec=None, with_unit=True):
    if v is None:
        return "—"
    if kind == "onoff":
        return "ON" if v >= 0.5 else "OFF"
    d = to_disp(kind, v, system)
    n = decimals(kind, system) if dec is None else dec
    s = f"{d:,.{n}f}"
    u = unit(kind, system)
    return f"{s} {u}".rstrip() if with_unit and u else s
