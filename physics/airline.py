"""The air line from the chamber to the generator: pressure loss and heat exchange.

1-D steady march along the pipe in N slices. Per slice:
  * friction (Darcy, Haaland f) plus fittings spread evenly along the line, for
    compressible flow at near-constant temperature over the slice:
        P₂² = P₁² − (f·dx/D + K·dx/L) · G² · R·T          G = ṁ/A (mass flux)
    This drops the small acceleration term; the march flags flow that nears
    choking (Mach ≥ 0.5) or runs out of pressure.
  * heat exchange with the surroundings, exact over the slice:
        T₂ = T_amb + (T₁ − T_amb)·exp(−U·πD·dx / (ṁ·c_p))
SI units: kg/s, Pa absolute, m, °C for temperatures passed in.
"""
import math
from dataclasses import dataclass

from . import properties as pr
from .generator import R_AIR, CP_AIR, GAMMA_AIR, ABS_ZERO_C

N_SLICES = 40
MACH_LIMIT = 0.5        # past this the simple model is unreliable and real lines choke


@dataclass(frozen=True)
class LineResult:
    ok: bool                 # False: the line can't carry this flow down to p_floor
    p_out: float             # Pa absolute at the far end (p_floor if not ok)
    t_out_c: float           # °C at the far end
    dp: float                # Pa lost
    velocity_in: float       # m/s at the chamber end
    velocity_out: float      # m/s at the far end
    mach_max: float
    heat_w: float            # W gained from the surroundings (negative = lost)
    reason: str = ""


def march(m_dot, p_in, t_in_c, t_amb_c, length, diameter, roughness, u_heat, k_fittings,
          p_floor, n=N_SLICES) -> LineResult:
    A = math.pi * diameter ** 2 / 4
    t_in = t_in_c - ABS_ZERO_C
    if m_dot <= 0 or length <= 0:
        return LineResult(True, p_in, t_in_c, 0.0, 0.0, 0.0, 0.0, 0.0)
    G = m_dot / A
    t_amb = t_amb_c - ABS_ZERO_C
    dx = length / n
    decay = math.exp(-u_heat * math.pi * diameter * dx / (m_dot * CP_AIR))
    P, T = p_in, t_in
    v_in = G * R_AIR * T / P
    mach = 0.0
    for _ in range(n):
        T2 = t_amb + (T - t_amb) * decay
        Tm = 0.5 * (T + T2)
        re = G * diameter / pr.air_viscosity(Tm + ABS_ZERO_C)
        f = pr.friction_factor(re, roughness / diameter)
        P2sq = P * P - (f * dx / diameter + k_fittings * dx / length) * G * G * R_AIR * Tm
        out_of_pressure = P2sq <= p_floor ** 2
        P2 = math.sqrt(max(P2sq, p_floor ** 2))
        mach = max(mach, G * R_AIR * T2 / P2 / math.sqrt(GAMMA_AIR * R_AIR * T2))
        if out_of_pressure or mach >= MACH_LIMIT:
            why = ("the air runs out of pressure before the end of the line" if out_of_pressure
                   else "the air nears the speed of sound in the line (choking)")
            return LineResult(False, p_floor, T2 + ABS_ZERO_C, p_in - p_floor, v_in, 0.0, mach,
                              m_dot * CP_AIR * (T2 - t_in), why)
        P, T = P2, T2
    v_out = G * R_AIR * T / P
    mach = max(mach, v_out / math.sqrt(GAMMA_AIR * R_AIR * T))
    return LineResult(True, P, T + ABS_ZERO_C, p_in - P, v_in, v_out, mach, m_dot * CP_AIR * (T - t_in))
