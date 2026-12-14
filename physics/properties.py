"""Physical properties. SI units; temperatures named *_c are °C."""
import math

R = 8.314462618          # J/(mol·K)
G = 9.80665              # m/s²
M_AIR = 0.0289647        # kg/mol
M_H2O = 0.01801528       # kg/mol
Y_O2 = 0.2095            # O₂ mole fraction of dry air
Y_AR = 0.0093            # argon mole fraction of dry air (about 2.4x as soluble as N₂)
Y_N2 = 1 - Y_O2 - Y_AR   # N₂, with the trace gases (CO₂ etc.) lumped in
GASES = (("O2", Y_O2), ("N2", Y_N2), ("Ar", Y_AR))

# Henry's-law solubility at 25 °C, converted from mol/(L·atm) to mol/(m³·Pa),
# with a van't Hoff temperature coefficient (K).
_HENRY = {
    "O2": (1.3e-3 * 1000 / 101325.0, 1700.0),
    "N2": (6.1e-4 * 1000 / 101325.0, 1300.0),
    "Ar": (1.4e-3 * 1000 / 101325.0, 1500.0),
}


def water_density(t_c):
    """Kell-type fit, kg/m³ (0–40 °C)."""
    return 1000.0 * (1 - (t_c + 288.9414) / (508929.2 * (t_c + 68.12963)) * (t_c - 3.9863) ** 2)


def water_viscosity(t_c):
    """Vogel equation, Pa·s."""
    return 2.414e-5 * 10 ** (247.8 / (t_c + 273.15 - 140.0))


def atm_pressure(alt_m):
    """International standard atmosphere, Pa."""
    return 101325.0 * (1 - 2.25577e-5 * alt_m) ** 5.25588


def henry(t_c, gas):
    """Solubility constant, mol/(m³·Pa)."""
    k298, c = _HENRY[gas]
    t_k = t_c + 273.15
    return k298 * math.exp(c * (1 / t_k - 1 / 298.15))


def air_viscosity(t_c):
    """Sutherland's law for air, Pa·s."""
    t = t_c + 273.15
    return 1.716e-5 * (t / 273.15) ** 1.5 * (273.15 + 110.4) / (t + 110.4)


def vapour_pressure(t_c):
    """Magnus formula, Pa."""
    return 610.94 * math.exp(17.625 * t_c / (t_c + 243.04))


def dew_point(p_v):
    """Inverse Magnus, °C (over liquid water)."""
    a = math.log(max(p_v, 1e-6) / 610.94)
    return 243.04 * a / (17.625 - a)


def dew_or_frost_point(p_v):
    """Temperature at which this vapour pressure condenses, °C: the dew point over water, or below
    0 °C the frost point over ice (Magnus over ice, Alduchov & Eskridge 1996), which is where frost forms."""
    td = dew_point(p_v)
    if td >= 0:
        return td
    a = math.log(max(p_v, 1e-6) / 611.15)
    return 272.55 * a / (22.452 - a)


def bubble_rise_speed(d, rho, mu):
    """Terminal rise speed of a bubble that behaves as a rigid sphere, m/s.

    River and tap water carry surfactants that stop the bubble surface from slipping, so small
    bubbles rise like rigid spheres. Haider & Levenspiel (1989) explicit fit for spheres:
    u* = (18/d*² + 0.591/√d*)⁻¹ with d* = d·(g·ρ·Δρ/μ²)^⅓ and u = u*·(μ·Δρ·g/ρ²)^⅓.
    About 0.12 m/s at 1 mm, 0.17 m/s at 1.5 mm, 0.27 m/s at 3 mm (10 °C)."""
    if d <= 0:
        return 0.0
    d_star = d * (G * rho * rho / (mu * mu)) ** (1 / 3)
    u_star = 1.0 / (18.0 / d_star ** 2 + 0.591 / math.sqrt(d_star))
    return u_star * (mu * G / rho) ** (1 / 3)


def segment_depth(area_frac):
    """Water depth as a share of the diameter for a horizontal circular pipe whose cross-section
    is this share full (circular segment; 0.5 -> 0.5)."""
    f = min(max(area_frac, 0.0), 1.0)
    lo, hi = 0.0, 2 * math.pi                    # central angle θ: area share = (θ − sin θ) / 2π
    for _ in range(60):
        th = 0.5 * (lo + hi)
        if (th - math.sin(th)) / (2 * math.pi) < f:
            lo = th
        else:
            hi = th
    th = 0.5 * (lo + hi)
    return (1 - math.cos(th / 2)) / 2


def friction_factor(re, rel_rough):
    """Darcy friction factor: laminar 64/Re, else the Haaland correlation."""
    if re <= 0:
        return 0.0
    if re < 2300:
        return 64.0 / re
    return (-1.8 * math.log10((rel_rough / 3.7) ** 1.11 + 6.9 / re)) ** -2
