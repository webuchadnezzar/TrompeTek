import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from physics import Inputs, solve, CATALOG, default_params, ASSUMPTIONS  # noqa: E402
from physics import properties as pr  # noqa: E402
from physics.units import FT, IN, CFS, CFM, PSI, fmt, to_disp, from_disp  # noqa: E402
from physics.failures import render, q, to_markdown  # noqa: E402


def ids(r):
    return {f[0] for f in r.failures}


# the pre-0.7 intake: air fed at exactly the set ratio, no mixing-head loss
FIXED = {"self_induct": 0.0, "mixhead_loss": 0.0}


def test_default_runs_in_expected_range():
    r = solve(Inputs())
    assert r.running
    assert 80 < r.p_gauge / PSI < 86          # 190 ft column ≈ 82 psig
    assert 30 < r.air_produced / CFM < 50     # self-inducting: ~0.75 free air per water at 1 cfs
    assert 0.5 < r.efficiency < 0.85
    assert r.worst != "FAIL"


def test_pressure_is_hydrostatic_without_air():
    inp = Inputs(air_ratio=0.0, river_flow=0.05 * CFS, diversion=1.0)
    r = solve(inp)
    rho = pr.water_density(inp.water_temp)
    static = rho * pr.G * inp.tail_height
    assert r.p_gauge == pytest.approx(static, rel=0.01)   # riser losses are tiny at low flow
    assert "NO_AIR" in ids(r)
    assert r.air_produced == 0


def test_efficiency_never_exceeds_one_across_sweep():
    for tail in (20, 60, 120, 190, 230):
        for d in (3, 7, 14):
            for ratio in (0.2, 0.6, 1.2):
                r = solve(Inputs(tail_height=tail * FT, downcomer_d=d * IN, air_ratio=ratio))
                assert 0 <= r.efficiency <= 1.0, (tail, d, ratio, r.efficiency)
                assert r.power_air <= r.power_water + 1e-9


def test_no_head():
    r = solve(Inputs(tail_height=250 * FT))
    assert "NO_HEAD" in ids(r) and not r.running and r.worst == "FAIL"


def test_bubble_stall_wide_pipe():
    r = solve(Inputs(downcomer_d=30 * IN))
    assert "BUBBLE_STALL" in ids(r) and r.air_produced == 0


def test_inlet_choke():
    r = solve(Inputs(air_ratio=1.5, tail_height=120 * FT))
    assert "INLET_CHOKE" in ids(r)
    assert r.void_top == pytest.approx(default_params()["alpha_max"], abs=0.01)


def test_air_bound():
    r = solve(Inputs(tail_height=240 * FT, downcomer_d=4 * IN, air_ratio=0.6), FIXED)
    assert ids(r) & {"AIR_BOUND", "AIR_REJECTED"}
    # self-inducting: a 1 ft fall can't even pay the mixing-head loss, so no air at all
    r = solve(Inputs(tail_height=244 * FT))
    assert "AIR_BOUND" in ids(r) and r.air_produced == 0


def test_free_fall_and_spillway():
    assert "FREE_FALL" in ids(solve(Inputs(tail_height=120 * FT)))
    assert "SPILLWAY" in ids(solve(Inputs(river_flow=20 * CFS, diversion=1.0)))


def test_high_friction():
    r = solve(Inputs(downcomer_d=2.5 * IN, riser_d=2.5 * IN, tail_height=120 * FT))
    assert "HIGH_FRICTION" in ids(r)


def test_carry_under_small_chamber():
    r = solve(Inputs(river_flow=20 * CFS, diversion=1.0, downcomer_d=30 * IN, riser_d=30 * IN,
                     chamber_d=1.0 * FT, chamber_len=1.0 * FT))
    assert "CARRY_UNDER" in ids(r)


def test_fizzy_when_dissolving_is_fast():
    prm = default_params()
    prm["k_L"] = 0.002
    r = solve(Inputs(water_temp=2.0, air_ratio=0.5), prm)   # cold water holds more gas; less air to share it
    assert "FIZZY_TAILRACE" in ids(r)
    assert r.o2_frac < pr.Y_O2      # O₂ dissolves preferentially


def test_no_dissolving_when_kl_zero():
    prm = default_params()
    prm["k_L"] = 0.0
    r = solve(Inputs(), prm)
    assert r.dissolved_frac == pytest.approx(0.0, abs=1e-9)


def test_demand_states():
    assert "AIR_STARVED" in ids(solve(Inputs(power_target=5000.0)))     # 5 kW: far more air than made
    assert "BLOW_OFF" in ids(solve(Inputs(power_target=30.0)))


def test_temperature_flags():
    assert "ICE" in ids(solve(Inputs(water_temp=0.5)))
    assert "WARM_WATER" in ids(solve(Inputs(water_temp=30)))


def test_no_pressure():
    assert "NO_PRESSURE" in ids(solve(Inputs(tail_height=2 * FT, head_height=40 * FT)))


def test_every_reported_failure_is_catalogued():
    for tail in (0, 100, 190, 245, 260):
        for d in (2, 7, 30):
            for supply in (0.05, 1, 30):
                r = solve(Inputs(tail_height=tail * FT, downcomer_d=d * IN, river_flow=supply * CFS, diversion=1.0))
                for fid, _ in r.failures:
                    assert fid in CATALOG


def test_solve_is_fast():
    t = time.perf_counter()
    for _ in range(20):
        solve(Inputs())
    assert (time.perf_counter() - t) / 20 < 0.03


def test_units_round_trip():
    for kind in ("length", "diameter", "flow", "airflow", "pressure", "velocity", "power", "temp"):
        for system in ("imperial", "metric"):
            assert from_disp(kind, to_disp(kind, 12.34, system), system) == pytest.approx(12.34)
    assert fmt("temp", 10, "imperial") == "50 °F"
    assert render(f"x {q('length', 3.048)}", "imperial") == "x 10 ft"


def test_catalog_markdown_and_assumptions():
    md = to_markdown()
    for m in CATALOG:
        assert m in md
    assert all(a.note for a in ASSUMPTIONS)


def test_cavitation_at_extreme_velocity():
    r = solve(Inputs(head_height=400 * FT, tail_height=100 * FT, downcomer_d=12 * IN, riser_d=24 * IN,
                     river_flow=200 * CFS, diversion=1.0, air_ratio=0.3), {"mixhead_loss": 0.0})
    assert "CAVITATION" in ids(r)      # (a mixing-head loss plunges the jet at atmosphere: no intake suction)


# ---- audit additions: numerical self-checks, conservation, regression, contracts ----

def _sweep():
    for tail in (20, 120, 190, 230):
        for d in (3, 7, 14):
            for ratio in (0.2, 0.6, 1.2):
                for sup in (0.3, 1, 5):
                    yield Inputs(tail_height=tail * FT, downcomer_d=d * IN, air_ratio=ratio,
                                 river_flow=sup * CFS, diversion=1.0)


def test_solution_closes_pressure_balance():
    """The reported (fine) solution must satisfy the balance the coarse search found."""
    for inp in _sweep():
        r = solve(inp)
        if r.q_water > 0 and not ids(r) & {"FREE_FALL"}:
            assert abs(r.residual) < 0.01, (inp, r.residual)


def test_march_converges_with_resolution():
    from physics import solver as S
    inp = Inputs(tail_height=20 * FT, downcomer_d=5 * IN, river_flow=5 * CFS, diversion=1.0)
    c = S._Ctx(inp, default_params())
    ref = S._march(c, 1 * CFS, 0, 1.0, 3200)["P_end"]
    coarse = S._march(c, 1 * CFS, 0, 1.0, S.N_SEARCH)["P_end"]
    assert abs(coarse - ref) / (ref - c.patm) < 0.002


def test_gas_mass_balance():
    """air in = produced + dissolved + separation/carry-under losses (nothing created or lost)."""
    prm = default_params()
    for inp in _sweep():
        r = solve(inp)
        if r.air_in <= 0:
            continue
        expected = r.air_in * (1 - r.dissolved_frac) * (1 - prm["detrain"]) * (1 - r.carry_under_frac)
        assert r.air_produced == pytest.approx(expected, rel=1e-9)


def test_energy_budget_closes_nonnegative():
    """The closing 'slip & mixing' term is a real dissipation, so it must not go negative.

    It used to dip to -7.7 % at tiny falls because dissolved air was charged the full compression
    work; it is now charged only up to the depth where it dissolved (KNOWN_ISSUES #17, fixed in 0.5)."""
    for inp in list(_sweep()) + [Inputs(tail_height=t * FT) for t in (200, 220, 230, 240)]:
        r = solve(inp)
        if r.power_water <= 0:
            continue
        assert r.power_other >= -0.005 * r.power_water, (inp, r.power_other / r.power_water)


def test_regression_default_snapshot():
    """Golden values for the default trompe. If physics changes on purpose, update these
    numbers AND bump MODEL_VERSION."""
    from physics.model import MODEL_VERSION
    r = solve(Inputs())
    assert MODEL_VERSION == "0.7"
    assert r.p_gauge / PSI == pytest.approx(82.6, abs=0.3)
    assert r.air_ratio_eff == pytest.approx(0.758, abs=0.01)           # self-inducting, under the 100% limit
    assert r.free_fall == 0.0                                           # KNOWN_ISSUES #1: no falling jet
    assert r.air_produced / CFM == pytest.approx(39.7, rel=0.03)
    assert r.air_produced_std / CFM == pytest.approx(40.8, rel=0.03)
    assert r.efficiency == pytest.approx(0.766, abs=0.01)
    assert r.power_target == 800.0                                      # 0.8 kW target, met exactly
    assert r.generator.power_electric == pytest.approx(800.0, rel=1e-3)
    assert r.air_delivered / CFM == pytest.approx(22.6, abs=0.3)        # the air that takes
    assert r.airline.dp / PSI == pytest.approx(0.60, abs=0.05)          # 300 ft of 1 in line


def test_validation_dynamic_earth_ballpark():
    """Loose check vs the Dynamic Earth HAC (Millar 2018): 2.1 bar g, efficiency ~50–75 %.
    Not a calibration: per-test head data is still needed (KNOWN_ISSUES #3)."""
    r = solve(Inputs(head_height=26.9, tail_height=21.9, downcomer_d=0.381, riser_d=0.574, chamber_d=1.5,
                     chamber_len=2.0, river_flow=0.29, diversion=1.0, air_ratio=0.33, power_target=0.0, water_temp=15,
                     air_temp=15, altitude=300))
    assert r.p_gauge / 1e5 == pytest.approx(2.15, abs=0.1)
    assert 0.5 < r.efficiency < 0.85


def test_sanitize_and_serialisation_round_trip():
    from physics.model import sanitize, to_dict, from_dict, INPUT_SPECS
    bad = Inputs(downcomer_d=-1.0, water_temp=99.0)
    clean, notes = sanitize(bad)
    assert clean.downcomer_d > 0 and clean.water_temp <= 40 and len(notes) == 2
    assert solve(bad).input_notes          # solver never runs on out-of-range inputs
    prm = default_params()
    prm["k_L"] = 0.0007
    inp2, prm2 = from_dict(to_dict(Inputs(tail_height=100 * FT), prm))
    assert inp2.tail_height == pytest.approx(100 * FT) and prm2["k_L"] == 0.0007
    assert len(INPUT_SPECS) == 17


def test_every_failure_mode_has_a_presentation():
    """Policy: every catalogued mode is animated, drawn, or logged; FAIL modes also get a dialog."""
    from ui.scene import FAILURE_FX, PRESENTATION, Scene
    assert set(PRESENTATION) == set(CATALOG)
    for name in FAILURE_FX.values():
        assert hasattr(Scene, name)


def test_river_diversion_sets_supply_and_default_is_unchanged():
    assert Inputs().water_supply == pytest.approx(1.0 * CFS)       # 5 cfs river × 20 %
    r = solve(Inputs(river_flow=8 * CFS, diversion=0.25))
    assert r.q_supply == pytest.approx(2 * CFS)
    # what isn't used (never diverted, or spilled back) stays in the river
    assert r.q_bypass == pytest.approx(8 * CFS - r.q_water)


def test_dry_river_flagged_only_when_bypass_is_thin():
    assert "DRY_RIVER" in ids(solve(Inputs(river_flow=1 * CFS, diversion=0.95)))
    assert "DRY_RIVER" not in ids(solve(Inputs()))
    # diverting everything but spilling most of it back is not a dry river
    assert "DRY_RIVER" not in ids(solve(Inputs(river_flow=20 * CFS, diversion=1.0)))
    r = solve(Inputs(diversion=0.0))
    assert "NO_HEAD" in ids(r) and "No water is diverted" in dict(r.failures)["NO_HEAD"]


def test_schema1_save_migrates_to_same_supply():
    from physics.model import from_dict
    old = {"schema": 1, "inputs": {"water_supply": 2.5 * CFS, "head_height": 70.0}, "params": {}}
    inp, _ = from_dict(old)
    assert inp.water_supply == pytest.approx(2.5 * CFS)
    assert inp.head_height == 70.0


def test_scfm_is_free_air_converted_to_standard_conditions():
    prm = default_params()
    r = solve(Inputs(air_rh=0.0, air_temp=20.0), prm)           # dry air at 68 °F, sea level: scfm == cfm
    assert r.air_produced_std == pytest.approx(r.air_produced, rel=1e-6)
    hi = solve(Inputs(air_rh=0.0, air_temp=20.0, altitude=1500.0), prm)
    assert hi.std_factor == pytest.approx(pr.atm_pressure(1500.0) / 101325.0, rel=1e-6)   # thin air: fewer scfm
    prm["std_temp"] = 0.0                                          # "normal" 0 °C reference
    n = solve(Inputs(air_rh=0.0, air_temp=20.0), prm)
    assert n.std_factor == pytest.approx(273.15 / 293.15, rel=1e-6)


def test_std_temp_menu_cycles_the_three_references():
    from ui.controls import advanced, nudge
    ctrl = next(c for c in advanced() if c.key == "std_temp")
    inp, prm = Inputs(), default_params()
    seen = [prm["std_temp"]]
    for _ in range(3):
        nudge(ctrl, inp, prm, -1, False, "imperial")
        seen.append(prm["std_temp"])
    assert [round(to_disp("temp", v, "imperial")) for v in seen] == [68, 60, 32, 32]


def test_delivered_humidity_set_by_water_temp_and_pressure_not_intake():
    a = solve(Inputs(air_rh=0.1))
    b = solve(Inputs(air_rh=0.95))
    assert a.dew_point_pressure == b.dew_point_pressure == pytest.approx(10.0)
    assert a.dew_point_atm == pytest.approx(b.dew_point_atm, abs=0.1)
    pv = pr.vapour_pressure(10.0) * a.p_atm / a.p_chamber      # saturated at the chamber, then expanded
    assert a.dew_point_atm == pytest.approx(pr.dew_or_frost_point(pv), abs=1e-6)   # frost point below 0 °C
    assert a.dew_point_atm < -10                                # ~80 psig: very dry once expanded
    assert b.moisture_removed > a.moisture_removed
    # self-inducting: the column balance sets the dry air carried, so a humid intake just draws more volume
    assert b.air_produced_std == pytest.approx(a.air_produced_std, rel=1e-6) and b.air_in > a.air_in
    fa, fb = solve(Inputs(air_rh=0.1, air_ratio=0.6), FIXED), solve(Inputs(air_rh=0.95, air_ratio=0.6), FIXED)
    assert fb.air_produced_std < fa.air_produced_std          # fixed ratio: less dry air per volume
    deep = solve(Inputs(tail_height=60.0, head_height=80.0))
    assert deep.dew_point_atm < a.dew_point_atm                # more pressure -> drier air


def test_line_condensate_when_air_line_colder_than_water():
    assert "LINE_CONDENSATE" not in ids(solve(Inputs(air_temp=15.0, water_temp=10.0)))
    r = solve(Inputs(air_temp=-5.0, water_temp=10.0))
    assert "LINE_CONDENSATE" in ids(r)
    assert any("ice" in d for i, d in r.failures if i == "LINE_CONDENSATE")


def test_weather_offset_shifts_atmosphere_and_env_page_lists_site_conditions():
    from ui.controls import ENVIRONMENT, advanced
    base, high = solve(Inputs()), solve(Inputs(baro_offset=3000.0))
    assert high.p_atm == pytest.approx(base.p_atm + 3000.0)
    keys = [c.key for c in ENVIRONMENT]
    assert keys[:5] == ["altitude", "baro_offset", "air_temp", "air_rh", "water_temp"]
    assert {"inlet_sat", "min_bypass"} <= set(keys)
    assert not {c.key for c in advanced()} & set(keys)
    lo = solve(Inputs(), {**default_params(), "inlet_sat": 0.6})
    assert lo.dissolved_frac > base.dissolved_frac          # undersaturated water soaks up more air


# ---- model 0.5 audit fixes ----

ADVANCED_SWEEP = [dict(C0=c0, alpha_max=am, v_gj=v, bubble_d0=d0, k_L=kl)
                  for c0 in (1.0, 1.2, 1.5) for am in (0.1, 0.4, 0.7) for v in (0.1, 0.5)
                  for d0 in (0.0005, 0.003, 0.02) for kl in (0.0, 0.002)]


def test_advanced_settings_stay_physical():
    """Every ADVANCED setting in range: efficiency 0-100 %, no negative air, energy budget closes,
    no MODEL_LIMIT. (C0 = 1.5 with a 0.66 choke limit used to give 134 % and negative airflow.)"""
    for prm in ADVANCED_SWEEP:
        for inp in (Inputs(), Inputs(air_ratio=2.0),
                    Inputs(tail_height=60 * FT, downcomer_d=12 * IN, river_flow=20 * CFS, diversion=1.0)):
            r = solve(inp, prm)
            assert 0.0 <= r.efficiency <= 1.0 and r.air_produced >= 0 and r.air_in >= 0, prm
            assert "MODEL_LIMIT" not in ids(r), (prm, r.capped)
            if r.power_water > 0:
                assert r.power_other >= -0.005 * r.power_water, (prm, r.power_other / r.power_water)


def test_bubbles_never_outrun_the_water():
    for prm in ({}, {"C0": 1.5, "alpha_max": 0.66}, {"C0": 1.3, "alpha_max": 0.6}):
        r = solve(Inputs(air_ratio=2.0), prm)
        for a, ub in zip(r.profile["alpha"], r.profile["ub"]):
            assert ub <= r.v_water_down / (1 - a) + 1e-9


def test_choke_cap_when_limit_is_unreachable():
    """alpha_max >= 1/C0: the drift-flux cap would divide by <= 0; the no-slip cap still holds."""
    from physics import solver as S
    jw = 1.0
    for am, c0 in ((0.4, 1.1), (0.66, 1.5), (0.7, 1.5)):
        cap = S._jg_cap(jw, c0, 0.25, am)
        assert 0 < cap <= am * jw / (1 - am) + 1e-12
    assert S._jg_cap(0.1, 1.1, 0.25, 0.4) == 0.0          # stalled: no air can be carried


def test_guard_caps_and_warns():
    from physics import solver as S
    from physics.model import Results
    r = Results(power_water=1000.0, power_air=1500.0, air_produced=0.03, air_in=0.04, power_other=-500.0)
    S._guard(r)
    assert r.efficiency == 1.0 and r.power_air == 1000.0 and r.air_produced == pytest.approx(0.02)
    assert any("efficiency" in x for x in r.capped) and any("energy" in x for x in r.capped)
    r = Results(power_water=1000.0, power_air=-10.0, air_produced=-0.01, air_in=-0.01)
    S._guard(r)
    assert r.air_produced == 0 and r.air_in == 0 and r.efficiency == 0 and "negative airflow" in r.capped
    r = Results(power_water=1000.0, power_air=float("nan"))
    S._guard(r)
    assert r.power_air == 0 and r.capped
    assert "MODEL_LIMIT" in CATALOG


def test_bubble_rise_speed_shrinks_with_size():
    rho, mu = pr.water_density(10), pr.water_viscosity(10)
    v = [pr.bubble_rise_speed(d, rho, mu) for d in (0.001, 0.0015, 0.003)]
    assert v[0] < v[1] < v[2]
    assert v[0] == pytest.approx(0.12, abs=0.02) and v[2] == pytest.approx(0.27, abs=0.03)
    r = solve(Inputs())
    assert r.profile["db"][-1] < 0.003 and r.v_bubble_bottom > 0


def test_chamber_fill_is_an_area_share():
    assert pr.segment_depth(0.5) == pytest.approx(0.5, abs=1e-9)
    assert pr.segment_depth(0.2) == pytest.approx(0.254, abs=0.002)
    assert pr.segment_depth(0.8) == pytest.approx(0.746, abs=0.002)


def test_argon_is_tracked_and_o2_still_reported():
    r = solve(Inputs())
    assert 0.18 < r.o2_frac < pr.Y_O2
    assert sum(y for _, y in pr.GASES) == pytest.approx(1.0)


def test_frost_point_below_zero():
    pv = pr.vapour_pressure(-10.0)                       # saturated over water at -10 °C
    assert pr.dew_or_frost_point(pv) > -10.0             # frost forms before dew
    assert pr.dew_or_frost_point(pr.vapour_pressure(5.0)) == pytest.approx(5.0, abs=1e-6)


def test_free_fall_starts_at_atmosphere_and_budget_closes():
    r = solve(Inputs(tail_height=120 * FT))
    assert r.free_fall > 0 and r.p_inlet == pytest.approx(r.p_atm)
    assert abs(r.power_other) < 0.15 * r.power_water and r.power_other >= 0


def test_cavitation_checks_lowest_pressure_in_the_pipe():
    r = solve(Inputs(head_height=400 * FT, tail_height=100 * FT, downcomer_d=12 * IN, riser_d=24 * IN,
                     river_flow=200 * CFS, diversion=1.0, air_ratio=0.3), {"mixhead_loss": 0.0})
    assert "CAVITATION" in ids(r)
    assert min(r.profile["P"]) >= 0


# ---- model 0.7: self-inducting intake, mixing-head loss, recalibration ----

def test_self_inducting_draws_air_until_the_column_balances():
    r = solve(Inputs())
    assert r.free_fall == 0 and "FREE_FALL" not in ids(r)
    assert abs(r.residual) < 0.01
    assert r.air_ratio_eff < Inputs().air_ratio                # balance below the valve: not limited
    old = solve(Inputs(air_ratio=0.6), FIXED)
    assert old.free_fall > 0 and r.air_produced > old.air_produced and r.efficiency > old.efficiency


def test_intake_limit_or_choke_leaves_free_fall_and_says_why():
    r = solve(Inputs(air_ratio=0.3))
    assert "FREE_FALL" in ids(r) and "air-intake limit" in dict(r.failures)["FREE_FALL"]
    assert r.air_ratio_eff == pytest.approx(0.3, rel=0.01)
    r = solve(Inputs(air_ratio=2.0, tail_height=120 * FT))
    assert "INLET_CHOKE" in ids(r) and r.void_top == pytest.approx(default_params()["alpha_max"], abs=0.01)


def test_mixing_head_loss_is_charged_and_flagged_on_small_falls():
    prm = default_params()
    r = solve(Inputs())
    assert r.mixhead_loss == pytest.approx(prm["mixhead_loss"])
    assert r.power_mixhead == pytest.approx(pr.water_density(10.0) * pr.G * r.q_water * r.mixhead_loss, rel=1e-6)
    assert "DETRAINMENT" not in ids(r)                         # 0.9 m of a 55 ft fall
    small = solve(Inputs(tail_height=235 * FT))                # 10 ft fall: 0.9 m is 30% of it
    assert "DETRAINMENT" in ids(small)
    assert small.power_other >= -0.005 * small.power_water
    none = solve(Inputs(), {"mixhead_loss": 0.0})
    assert none.efficiency > r.efficiency and none.mixhead_loss == 0
    assert solve(Inputs(air_ratio=0.0)).mixhead_loss == 0      # no air drawn, no mixing head at work


def test_gross_efficiency_adds_back_only_the_dissolved_air():
    r = solve(Inputs())
    assert r.efficiency < r.efficiency_gross <= 1.0
    dry = solve(Inputs(), {"k_L": 0.0})
    assert dry.efficiency_gross == pytest.approx(dry.efficiency, rel=1e-6)


def test_spilling_self_inducting_trompe_settles_at_a_balance():
    for inp in (Inputs(river_flow=20 * CFS, diversion=1.0),
                Inputs(tail_height=20 * FT, downcomer_d=3 * IN, river_flow=5 * CFS, diversion=1.0)):
        r = solve(inp)
        assert "SPILLWAY" in ids(r) and r.air_produced > 0
        assert abs(r.residual) < 0.01 and r.free_fall == 0


def test_old_saves_take_the_recalibrated_defaults_unless_changed():
    from physics.model import from_dict, to_dict
    old = to_dict(Inputs(), {**default_params(), "alpha_max": 0.40, "k_L": 4.0e-4, "C0": 1.2})
    old["model"] = "0.6"
    _, prm = from_dict(old)
    assert prm["alpha_max"] == default_params()["alpha_max"] and prm["k_L"] == default_params()["k_L"]
    assert prm["C0"] == 1.2                                         # a player's own change is kept
    old["params"]["k_L"] = 0.002
    assert from_dict(old)[1]["k_L"] == 0.002
    new = to_dict(Inputs(), {**default_params(), "alpha_max": 0.40})
    assert from_dict(new)[1]["alpha_max"] == 0.40                   # 0.7 saves are taken as they are


def test_damaged_saves_load_safely():
    """Hand-edited or corrupt saves never crash the solver: bad values take defaults or are clamped."""
    import json
    import math
    from physics.model import from_dict, to_dict, SaveError, SPEC
    from physics.assumptions import BY_KEY

    good = to_dict(Inputs(), default_params())
    first = next(iter(good["inputs"]))
    cases = {
        "NaN input": {first: float("nan")},
        "inf input": {first: float("inf")},
        "text input": {first: "abc"},
        "bool input": {first: True},
        "null input": {first: None},
    }
    for name, change in cases.items():
        d = json.loads(json.dumps(good))
        d["inputs"].update(change)
        notes = []
        inp, prm = from_dict(d, notes)
        assert getattr(inp, first) == getattr(Inputs(), first), name
        assert notes, name
        assert math.isfinite(solve(inp, prm).p_gauge), name

    for fill in (0.0, -1e9, 1e9, float("nan"), "x", None):
        d = json.loads(json.dumps(good))
        d["params"] = {k: fill for k in d["params"]}
        notes = []
        inp, prm = from_dict(d, notes)
        for k, v in prm.items():
            a = BY_KEY[k]
            assert math.isfinite(v), k
            if a.choices:
                assert v in a.choices, k
            elif a.adjustable:
                assert a.lo <= v <= a.hi, (k, v)
            else:
                assert v == a.value, k                 # fixed assumptions can't be changed by a save
        assert notes
        assert math.isfinite(solve(inp, prm).p_gauge), fill

    for junk in ([1, 2], "text", 3, None, {"inputs": [1, 2]}, {"params": "x"}):
        with pytest.raises(SaveError):
            from_dict(junk)

    huge = json.loads(json.dumps(good))
    huge["inputs"][first] = 1e30
    inp, _ = from_dict(huge)
    assert getattr(inp, first) == SPEC[first].hi


def test_failures_md_is_current():
    """FAILURES.md is generated; regenerate it rather than edit it by hand."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "FAILURES.md")
    with open(path) as fh:
        assert fh.read() == to_markdown(), \
            "FAILURES.md is stale: run  .venv/bin/python -m physics --failures > FAILURES.md"
