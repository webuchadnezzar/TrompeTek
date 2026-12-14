"""Compressed air -> electricity: an air expander driving a generator. ESTIMATE only.

Model (ideal gas, steady flow, adiabatic expander):
    pressure ratio        PR    = P_in / P_out                   (both ABSOLUTE)
    ideal exhaust temp    T_s   = T_in · PR^(−(γ−1)/γ)
    ideal enthalpy drop   Δh_s  = c_p · (T_in − T_s)              J/kg
    shaft power           P_sh  = ṁ · Δh_s · η_expander
    electrical power      P_e   = P_sh · η_generator · η_electrical
    energy over a time    E     = P_e · t

Units are SI throughout (kg/s, Pa absolute, °C for temperatures passed in, W, J),
matching the rest of the physics package. Flow must be a MASS flow, or a STANDARD
volumetric flow with its reference pressure and temperature stated: a volume of
air means nothing until you say at what pressure and temperature it was measured.
Tank or line pressure alone is not airflow and not stored energy.
"""
import math
from dataclasses import dataclass

from . import properties as pr

GAMMA_AIR = 1.4                                     # ratio of specific heats, dry air near room temperature
R_AIR = pr.R / pr.M_AIR                             # specific gas constant of dry air, ≈ 287.05 J/(kg·K)
CP_AIR = GAMMA_AIR * R_AIR / (GAMMA_AIR - 1)        # ≈ 1004.7 J/(kg·K), from γ and R (ideal gas)
ABS_ZERO_C = -273.15


class GeneratorInputError(ValueError):
    """An input the generator model cannot use. The message says what to fix."""


@dataclass(frozen=True)
class StandardRef:
    """Reference conditions for a standard volumetric flow (scfm, Sm³/min, Nm³/h…).

    There is no default on purpose: "standard" means 68 °F to one maker, 60 °F to
    another and 0 °C ("normal") to a third.
    """
    p_abs: float        # Pa, absolute
    t_c: float          # °C


@dataclass(frozen=True)
class GeneratorEstimate:
    label: str                  # always "ESTIMATE"
    mass_flow: float            # kg/s dry air through the expander
    p_in: float                 # Pa absolute
    p_out: float                # Pa absolute
    pressure_ratio: float
    t_in_c: float
    t_out_ideal_c: float        # isentropic exhaust temperature
    t_out_c: float              # exhaust temperature with the expander's losses
    dh_ideal: float             # J/kg, isentropic enthalpy drop
    power_ideal: float          # W, ṁ·Δh_s (a perfect expander)
    power_shaft: float          # W
    power_electric: float       # W
    duration_s: float
    energy_j: float             # J over duration_s
    expander_eff: float
    generator_eff: float
    electrical_eff: float

    @property
    def power_kw(self) -> float:
        return self.power_electric / 1000.0

    @property
    def energy_kwh(self) -> float:
        return self.energy_j / 3.6e6


ASSUMPTIONS_TEXT = (
    "Estimate, not a rating: real expanders have their own maps, leaks and part-load behaviour.",
    f"Air is a dry ideal gas, γ = {GAMMA_AIR}, R = {R_AIR:.2f} J/(kg·K), c_p = {CP_AIR:.1f} J/(kg·K), constant.",
    "Adiabatic expansion: the isentropic enthalpy drop times the expander's isentropic efficiency.",
    "Steady flow; inlet and exhaust kinetic energy ignored.",
    "Exhaust icing, moisture and inlet re-heating are not modelled.",
)


# ---------------------------------------------------------------- conversions --
def gauge_to_abs(p_gauge: float, p_atm: float) -> float:
    """Gauge -> absolute pressure, Pa. p_atm is the local atmosphere (absolute)."""
    _finite("Atmospheric pressure", p_atm)
    if p_atm <= 0:
        raise GeneratorInputError("Atmospheric pressure must be above zero (absolute).")
    _finite("Gauge pressure", p_gauge)
    p = p_gauge + p_atm
    if p <= 0:
        raise GeneratorInputError("That gauge pressure is below a perfect vacuum.")
    return p


def std_flow_to_mass(q_std: float, ref: StandardRef) -> float:
    """Standard volumetric flow (m³/s at ref) -> mass flow of dry air, kg/s."""
    if not isinstance(ref, StandardRef):
        raise GeneratorInputError("A standard flow needs its reference pressure and temperature (StandardRef).")
    _check_abs("Reference pressure", ref.p_abs)
    _check_temp("Reference temperature", ref.t_c)
    _finite("Standard flow", q_std)
    return q_std * ref.p_abs / (R_AIR * (ref.t_c - ABS_ZERO_C))


def actual_flow_to_mass(q_actual: float, p_abs: float, t_c: float) -> float:
    """Actual volumetric flow (m³/s measured at p_abs and t_c, e.g. at line pressure) -> kg/s."""
    return std_flow_to_mass(q_actual, StandardRef(p_abs, t_c))


# ------------------------------------------------------------------ the model --
def estimate(*, p_in_abs: float, t_in_c: float, p_out_abs: float,
             expander_eff: float, generator_eff: float, electrical_eff: float = 1.0,
             mass_flow: float | None = None, std_flow: float | None = None, std_ref: StandardRef | None = None,
             duration_s: float = 3600.0) -> GeneratorEstimate:
    """Electrical output of an air expander + generator. Pressures are ABSOLUTE Pa
    (use gauge_to_abs first). Give exactly one of mass_flow or std_flow + std_ref.
    Zero flow gives zero power; anything impossible raises GeneratorInputError."""
    if (mass_flow is None) == (std_flow is None):
        raise GeneratorInputError("Give the airflow exactly once: either a mass flow or a standard flow.")
    if std_flow is not None:
        if std_ref is None:
            raise GeneratorInputError("A standard flow needs its reference pressure and temperature.")
        m = std_flow_to_mass(std_flow, std_ref)
    else:
        if std_ref is not None:
            raise GeneratorInputError("A reference condition only applies to a standard flow, not a mass flow.")
        _finite("Mass flow", mass_flow)
        m = mass_flow
    if m < 0:
        raise GeneratorInputError("Airflow can't be negative.")

    _check_abs("Inlet pressure", p_in_abs)
    _check_abs("Exhaust pressure", p_out_abs)
    if p_out_abs >= p_in_abs:
        raise GeneratorInputError("Exhaust pressure is at or above inlet pressure: air won't flow "
                                  "through the expander, so it makes no power.")
    _check_temp("Inlet temperature", t_in_c)
    for name, eff in (("Expander efficiency", expander_eff), ("Generator efficiency", generator_eff),
                      ("Electrical-system efficiency", electrical_eff)):
        _finite(name, eff)
        if not 0.0 <= eff <= 1.0:
            raise GeneratorInputError(f"{name} must be between 0 and 1 (got {eff:g}).")
    _finite("Duration", duration_s)
    if duration_s < 0:
        raise GeneratorInputError("Duration can't be negative.")

    t_in = t_in_c - ABS_ZERO_C
    pr_ratio = p_in_abs / p_out_abs
    t_s = t_in * pr_ratio ** (-(GAMMA_AIR - 1) / GAMMA_AIR)
    dh_s = CP_AIR * (t_in - t_s)
    t_out = t_in - expander_eff * dh_s / CP_AIR
    p_ideal = m * dh_s
    p_shaft = p_ideal * expander_eff
    p_elec = p_shaft * generator_eff * electrical_eff
    return GeneratorEstimate(
        label="ESTIMATE", mass_flow=m, p_in=p_in_abs, p_out=p_out_abs, pressure_ratio=pr_ratio,
        t_in_c=t_in_c, t_out_ideal_c=t_s + ABS_ZERO_C, t_out_c=t_out + ABS_ZERO_C, dh_ideal=dh_s,
        power_ideal=p_ideal, power_shaft=p_shaft, power_electric=p_elec, duration_s=duration_s,
        energy_j=p_elec * duration_s, expander_eff=expander_eff, generator_eff=generator_eff,
        electrical_eff=electrical_eff)


# -------------------------------------------------------------------- checks --
def _finite(name, v):
    if v is None or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise GeneratorInputError(f"{name} must be a finite number (got {v!r}).")


def _check_abs(name, p):
    _finite(name, p)
    if p <= 0:
        raise GeneratorInputError(f"{name} must be absolute and above zero (got {p:g} Pa). "
                                  "Convert gauge readings with gauge_to_abs().")


def _check_temp(name, t_c):
    _finite(name, t_c)
    if t_c <= ABS_ZERO_C:
        raise GeneratorInputError(f"{name} is at or below absolute zero (got {t_c:g} °C).")
