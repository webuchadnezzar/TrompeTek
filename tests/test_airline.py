import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from physics import Inputs, solve, default_params  # noqa: E402
from physics import airline, properties as pr  # noqa: E402
from physics.generator import R_AIR, CP_AIR  # noqa: E402
from physics.units import FT, IN, PSI, P_STD  # noqa: E402

M = 0.0146                 # kg/s ≈ 25 scfm
P_IN = 6.7e5               # Pa absolute ≈ 82.6 psig
LINE = dict(roughness=4.5e-5, k_fittings=0.0, p_floor=P_STD)


def ids(r):
    return {f[0] for f in r.failures}


# ---- the line on its own ---------------------------------------------------------
def test_zero_length_line_changes_nothing():
    ln = airline.march(M, P_IN, 10.0, -20.0, 0.0, 0.0254, u_heat=5.0, **LINE)
    assert ln.ok and ln.p_out == P_IN and ln.t_out_c == 10.0 and ln.dp == 0.0


def test_insulated_line_keeps_its_temperature():
    ln = airline.march(M, P_IN, 10.0, 35.0, 500.0, 0.0254, u_heat=0.0, **LINE)
    assert ln.t_out_c == pytest.approx(10.0) and ln.heat_w == pytest.approx(0.0, abs=1e-9)


@pytest.mark.parametrize("t_amb", [-20.0, 35.0])
def test_temperature_follows_the_exact_exponential(t_amb):
    L, D, U = 120.0, 0.0254, 5.0
    ln = airline.march(M, P_IN, 10.0, t_amb, L, D, u_heat=U, **LINE)
    expect = t_amb + (10.0 - t_amb) * math.exp(-U * math.pi * D * L / (M * CP_AIR))
    assert ln.t_out_c == pytest.approx(expect, abs=1e-9)
    assert ln.heat_w == pytest.approx(M * CP_AIR * (expect - 10.0), rel=1e-9)
    assert (ln.heat_w > 0) == (t_amb > 10.0)          # warm day: the line heats the air


def test_long_line_reaches_ambient():
    ln = airline.march(M, P_IN, 10.0, -5.0, 2000.0, 0.05, u_heat=10.0, **LINE)
    assert ln.t_out_c == pytest.approx(-5.0, abs=0.01)


def test_small_drop_matches_incompressible_darcy():
    L, D, T = 91.44, 0.0254, 10.0
    ln = airline.march(M, P_IN, T, T, L, D, u_heat=0.0, **LINE)
    rho = P_IN / (R_AIR * (T + 273.15))
    v = M / (rho * math.pi * D ** 2 / 4)
    f = pr.friction_factor(rho * v * D / pr.air_viscosity(T), 4.5e-5 / D)
    darcy = f * L / D * rho * v * v / 2
    assert ln.dp == pytest.approx(darcy, rel=0.02)
    assert ln.dp / PSI == pytest.approx(0.68, abs=0.05)            # by hand: ≈ 0.7 psi
    assert ln.velocity_out > ln.velocity_in                        # gas expands as it loses pressure


def test_fittings_add_loss_and_narrow_lines_lose_far_more():
    base = airline.march(M, P_IN, 10.0, 10.0, 91.44, 0.0254, u_heat=0.0, **LINE)
    fit = airline.march(M, P_IN, 10.0, 10.0, 91.44, 0.0254, u_heat=0.0, **{**LINE, "k_fittings": 10.0})
    half = airline.march(M, P_IN, 10.0, 10.0, 91.44, 0.0127, u_heat=0.0, **LINE)
    assert fit.dp > base.dp
    assert half.dp > 20 * base.dp                                  # Δp ∝ ~D⁻⁵


@pytest.mark.parametrize("D, word", [(0.0095, "pressure"), (0.00635, "speed of sound")])
def test_too_small_line_cannot_carry_the_flow(D, word):
    ln = airline.march(M, P_IN, 10.0, 10.0, 91.44, D, u_heat=0.0, **LINE)
    assert not ln.ok and word in ln.reason and ln.p_out == P_STD


# ---- wired into the trompe -----------------------------------------------------
def test_line_settings_are_design_inputs_with_defaults():
    inp = Inputs()
    assert inp.air_line_len == pytest.approx(300 * FT) and inp.air_line_d == pytest.approx(1 * IN)
    from ui.controls import GENERATOR
    assert {"air_line_len", "air_line_d", "line_U", "line_K"} <= {c.key for c in GENERATOR}


def test_air_line_does_not_change_the_trompe():
    a, b = solve(Inputs()), solve(Inputs(air_line_d=0.25 * IN))
    assert (a.air_produced, a.p_chamber, a.efficiency) == (b.air_produced, b.p_chamber, b.efficiency)


def test_line_loss_warning_and_more_air_for_the_same_power():
    base, thin = solve(Inputs(power_target=600.0)), solve(Inputs(power_target=600.0, air_line_d=0.5 * IN))
    assert "AIR_LINE_LOSS" not in ids(base) and "AIR_LINE_LOSS" in ids(thin)
    assert thin.generator.power_electric == pytest.approx(base.generator.power_electric, rel=1e-3)
    assert thin.air_delivered > base.air_delivered                 # lost pressure is paid for in air


def test_small_line_caps_the_power_below_the_target():
    r = solve(Inputs(air_line_d=0.25 * IN))
    assert "AIR_LINE_CHOKED" in ids(r)
    assert r.power_line_max is not None and r.generator.power_electric == pytest.approx(r.power_line_max, rel=1e-3)
    assert r.generator.power_electric < r.power_target
    assert r.air_delivered < r.air_produced                        # more air would only lose more in the line
    assert r.worst != "FAIL" and r.running                         # the trompe itself still runs
    for k in (0.97, 1.03):                                         # it really is the line's best flow
        from physics import solver
        c = solver._Ctx(Inputs(air_line_d=0.25 * IN), default_params()); c.pc = r.p_chamber
        g = solver._gen_power(c, r.generator.mass_flow * k)[1]
        assert g is None or g.power_electric <= r.generator.power_electric * 1.001


def test_warm_line_heats_the_air_so_the_target_needs_less_air():
    prm = default_params()
    warm = solve(Inputs(air_temp=30.0), prm)
    insul = solve(Inputs(air_temp=30.0), {**prm, "line_U": 0.0})   # insulated: air stays at water temp
    assert insul.generator.t_in_c == pytest.approx(10.0, abs=0.01)
    assert warm.generator.t_in_c > 25.0
    assert warm.air_delivered < insul.air_delivered
    assert warm.generator.power_electric == pytest.approx(insul.generator.power_electric, rel=1e-3)


def test_expander_frost_when_exhaust_is_below_freezing_and_dew_point():
    r = solve(Inputs())                                             # 6.6:1 expansion: exhaust ≈ −60 °C
    assert "EXPANDER_FROST" in ids(r)
    assert r.generator.t_out_c < 0 and r.generator.t_out_c < r.gen_exhaust_dew
    mild = solve(Inputs(tail_height=5.0, air_temp=40.0))           # low ratio, line warms the air
    assert mild.generator.t_out_c > 0 and "EXPANDER_FROST" not in ids(mild)
