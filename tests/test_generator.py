import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from physics import Inputs, solve, default_params  # noqa: E402
from physics import generator as gen  # noqa: E402
from physics.units import CFM, PSI, P_STD, fmt  # noqa: E402

BASE = dict(t_in_c=20.0, p_out_abs=P_STD, expander_eff=1.0, generator_eff=1.0)


# ---- constants and unit conversions ------------------------------------------
def test_air_constants_come_from_gamma_and_gas_constant():
    assert gen.R_AIR == pytest.approx(287.05, abs=0.01)
    assert gen.CP_AIR == pytest.approx(1004.7, abs=0.1)
    assert gen.CP_AIR - gen.CP_AIR / gen.GAMMA_AIR == pytest.approx(gen.R_AIR)    # c_p − c_v = R


def test_scfm_to_mass_flow():
    # 1 scfm at 14.696 psia, 68 °F: ρ = 101325 / (287.05 · 293.15) = 1.2041 kg/m³
    m = gen.std_flow_to_mass(1 * CFM, gen.StandardRef(P_STD, 20.0))
    assert m == pytest.approx(1 * CFM * 1.2041, rel=1e-4)
    assert m * 60 / 0.45359237 == pytest.approx(0.0752, rel=1e-3)                  # ≈ 0.075 lb/min per scfm
    # the same volume at a 0 °C "normal" reference is denser: the reference must be stated
    m0 = gen.std_flow_to_mass(1 * CFM, gen.StandardRef(P_STD, 0.0))
    assert m0 / m == pytest.approx(293.15 / 273.15, rel=1e-9)


def test_actual_flow_at_line_pressure_is_not_standard_flow():
    """1 cfm measured at 100 psig carries about 7.8× the air of 1 scfm."""
    p_line = gen.gauge_to_abs(100 * PSI, P_STD)
    actual = gen.actual_flow_to_mass(1 * CFM, p_line, 20.0)
    std = gen.std_flow_to_mass(1 * CFM, gen.StandardRef(P_STD, 20.0))
    assert actual / std == pytest.approx(p_line / P_STD, rel=1e-9)
    assert actual / std == pytest.approx(7.80, abs=0.01)


def test_display_units():
    assert fmt("power_e", 1500.0, "imperial") == "1.50 kW"           # electrical power: kW in both systems
    assert fmt("energy", 3.6e6 * 12.5, "metric") == "12.5 kWh"
    assert fmt("hours", 86400.0, "imperial") == "24 h"


# ---- pressure conversion -------------------------------------------------------
def test_gauge_to_absolute():
    assert gen.gauge_to_abs(0.0, P_STD) == P_STD
    assert gen.gauge_to_abs(100 * PSI, P_STD) / PSI == pytest.approx(114.696, abs=1e-3)
    with pytest.raises(gen.GeneratorInputError, match="vacuum"):
        gen.gauge_to_abs(-2 * P_STD, P_STD)
    with pytest.raises(gen.GeneratorInputError, match="Atmospheric"):
        gen.gauge_to_abs(1000.0, 0.0)


def test_gauge_pressure_passed_as_absolute_is_caught_when_impossible():
    # 0 psig passed straight in as "absolute" is 0 Pa: rejected with a hint to convert
    with pytest.raises(gen.GeneratorInputError, match="gauge_to_abs"):
        gen.estimate(mass_flow=0.01, p_in_abs=0.0, **BASE)


def test_pressure_ratio_uses_absolute_pressures():
    e = gen.estimate(mass_flow=0.01, p_in_abs=gen.gauge_to_abs(100 * PSI, P_STD), **BASE)
    assert e.pressure_ratio == pytest.approx(114.696 / 14.696, rel=1e-4)       # not 100 / 0


# ---- zero, invalid and impossible inputs ---------------------------------------
def test_zero_flow_gives_zero_power():
    e = gen.estimate(mass_flow=0.0, p_in_abs=7 * P_STD, **BASE)
    assert e.power_electric == 0.0 and e.energy_kwh == 0.0
    s = gen.estimate(std_flow=0.0, std_ref=gen.StandardRef(P_STD, 20.0), p_in_abs=7 * P_STD, **BASE)
    assert s.power_electric == 0.0


@pytest.mark.parametrize("p_out", [7 * P_STD, 8 * P_STD])
def test_exhaust_at_or_above_inlet_is_rejected(p_out):
    with pytest.raises(gen.GeneratorInputError, match="at or above inlet"):
        gen.estimate(mass_flow=0.01, p_in_abs=7 * P_STD, t_in_c=20.0, p_out_abs=p_out,
                     expander_eff=0.6, generator_eff=0.9)


@pytest.mark.parametrize("kwargs, msg", [
    (dict(mass_flow=-0.01), "negative"),
    (dict(mass_flow=float("nan")), "finite"),
    (dict(mass_flow=None), "exactly once"),
    (dict(mass_flow=0.01, std_flow=1.0), "exactly once"),
    (dict(std_flow=1.0), "reference"),
    (dict(mass_flow=0.01, std_ref=gen.StandardRef(P_STD, 20.0)), "only applies"),
    (dict(mass_flow=0.01, expander_eff=1.2), "between 0 and 1"),
    (dict(mass_flow=0.01, generator_eff=-0.1), "between 0 and 1"),
    (dict(mass_flow=0.01, electrical_eff=2.0), "between 0 and 1"),
    (dict(mass_flow=0.01, t_in_c=-300.0), "absolute zero"),
    (dict(mass_flow=0.01, duration_s=-1.0), "Duration"),
])
def test_invalid_inputs_have_clear_errors(kwargs, msg):
    args = {**BASE, "p_in_abs": 7 * P_STD, **kwargs}
    with pytest.raises(gen.GeneratorInputError, match=msg):
        gen.estimate(**args)


# ---- known illustrative case ----------------------------------------------------
def test_known_case_one_kg_per_s_ratio_seven_at_20c():
    """1 kg/s of air, 7:1 absolute, 20 °C inlet. By hand:
    T_s = 293.15 · 7^(−0.4/1.4) = 168.12 K (−105.0 °C)
    Δh_s = 1004.7 · (293.15 − 168.12) = 125.6 kJ/kg
    with η = 0.60 · 0.90 · 0.95 -> 64.4 kW electric, 1546 kWh per day."""
    e = gen.estimate(mass_flow=1.0, p_in_abs=7 * P_STD, t_in_c=20.0, p_out_abs=P_STD,
                     expander_eff=0.60, generator_eff=0.90, electrical_eff=0.95, duration_s=86400.0)
    assert e.label == "ESTIMATE"
    assert e.t_out_ideal_c == pytest.approx(-105.0, abs=0.1)
    assert e.dh_ideal == pytest.approx(125.6e3, rel=1e-3)
    assert e.power_ideal == pytest.approx(e.dh_ideal)
    assert e.power_shaft == pytest.approx(0.60 * e.dh_ideal)
    assert e.power_kw == pytest.approx(64.4, abs=0.1)
    assert e.energy_kwh == pytest.approx(e.power_kw * 24, rel=1e-12)
    assert e.t_in_c > e.t_out_c > e.t_out_ideal_c                     # losses leave the exhaust warmer


def test_power_scales_with_flow_and_efficiencies_and_grows_with_ratio():
    a = gen.estimate(mass_flow=0.01, p_in_abs=5 * P_STD, **BASE)
    b = gen.estimate(mass_flow=0.02, p_in_abs=5 * P_STD, **BASE)
    c = gen.estimate(mass_flow=0.01, p_in_abs=8 * P_STD, **BASE)
    assert b.power_electric == pytest.approx(2 * a.power_electric)
    assert c.power_electric > a.power_electric
    half = gen.estimate(mass_flow=0.01, p_in_abs=5 * P_STD, **{**BASE, "expander_eff": 0.5})
    assert half.power_electric == pytest.approx(0.5 * a.power_electric)


def test_adiabatic_ideal_never_beats_isothermal_limit():
    """Isothermal expansion (ṁ·R·T·ln PR) is the most work the air can give at inlet temperature."""
    e = gen.estimate(mass_flow=1.0, p_in_abs=7 * P_STD, **BASE)
    iso = gen.R_AIR * (20.0 + 273.15) * math.log(7)
    assert e.power_ideal < iso


# ---- wired into the trompe ------------------------------------------------------
def test_trompe_generator_runs_on_the_delivered_air():
    prm = default_params()
    r = solve(Inputs(), prm)
    g = r.generator
    assert g is not None and g.label == "ESTIMATE"
    assert g.p_in == pytest.approx(r.p_chamber - r.airline.dp) and g.p_out == pytest.approx(r.p_atm)
    assert g.t_in_c == pytest.approx(r.airline.t_out_c)
    ref = gen.StandardRef(P_STD, prm["std_temp"])
    assert g.mass_flow == pytest.approx(gen.std_flow_to_mass(r.air_delivered_std, ref))
    assert g.duration_s == prm["gen_duration"]
    assert 0 < g.power_electric < r.power_air          # can't get back more than the air carries
    assert g.power_electric == pytest.approx(r.power_target, rel=1e-3)   # default target 0.8 kW, met


def test_generator_settings_never_change_the_trompe_itself():
    """The generator decides how much air is drawn, never how much the trompe makes or at what pressure."""
    base = solve(Inputs())
    off = solve(Inputs(), {**default_params(), "expander_eff": 0.0})
    assert off.generator is None and off.air_delivered == 0.0       # can't make power: draws no air
    assert (off.air_produced, off.p_chamber, off.efficiency) == (base.air_produced, base.p_chamber,
                                                                 base.efficiency)


def test_trompe_without_air_has_no_generator_and_says_why():
    r = solve(Inputs(power_target=0.0))
    assert r.generator is None and "No air" in r.gen_note
    r = solve(Inputs(air_ratio=0.0))
    assert r.generator is None


def test_generator_settings_in_generator_section_and_duration_cycles():
    from ui.controls import GENERATOR, MAIN, advanced, nudge
    ctrls = {c.key: c for c in GENERATOR}
    gen = {"power_target", "air_line_len", "air_line_d", "line_U", "line_K"} | {
        "expander_eff", "generator_eff", "electrical_eff", "gen_duration"}
    assert gen <= set(ctrls)
    assert not gen & {c.key for c in MAIN + advanced()}       # each row shows once
    assert {"expander_eff", "generator_eff", "electrical_eff", "gen_duration"} <= set(ctrls)
    inp, prm = Inputs(), default_params()
    nudge(ctrls["gen_duration"], inp, prm, +1, False, "metric")
    assert prm["gen_duration"] == 7 * 86400.0


# ---- the power target --------------------------------------------------------------
@pytest.mark.parametrize("target", [30.0, 300.0, 800.0])
def test_power_target_is_met_when_air_and_line_allow(target):
    r = solve(Inputs(power_target=target))
    assert r.generator.power_electric == pytest.approx(target, rel=1e-3)
    assert r.air_delivered == pytest.approx(r.air_demand) and r.air_demand < r.air_produced


def test_more_power_needs_more_air():
    a, b = solve(Inputs(power_target=300.0)), solve(Inputs(power_target=600.0))
    assert b.air_demand > 1.9 * a.air_demand          # slightly more than double: line losses grow


def test_target_above_production_starves_and_uses_all_the_air():
    r = solve(Inputs(power_target=5000.0))
    assert "AIR_STARVED" in {f for f, _ in r.failures}
    assert r.air_delivered == pytest.approx(r.air_produced)
    assert 0 < r.generator.power_electric < 5000.0


def test_power_target_is_a_generator_input_in_kwh_per_hour():
    from ui.controls import GENERATOR, show
    ctrl = next(c for c in GENERATOR if c.key == "power_target")
    assert show(ctrl, Inputs(), default_params(), "imperial") == "0.80 kW"


def test_game_clock_format():
    from ui.scene import game_clock
    assert game_clock(0) == "0:00:00 h"
    assert game_clock(3725.9) == "1:02:05 h"
    assert game_clock(30 * 3600 + 59) == "30:00:59 h"
    assert game_clock(-5) == "0:00:00 h"
