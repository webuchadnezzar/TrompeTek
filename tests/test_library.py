"""Trompe Library: every real site loads into a valid design that runs near its recorded pressure."""
import pytest

from physics import solve, default_params
from physics.library import SITES, SITE
from physics.model import SPEC, sanitize
from physics.units import PSI



def test_every_site_sets_every_input_inside_its_range():
    for s in SITES:
        inp = s.make_inputs()
        assert sanitize(inp)[1] == [], s.key
        assert set(s.documented) <= set(SPEC), s.key
        assert set(s.notes) <= set(SPEC), s.key


@pytest.mark.parametrize("key", [s.key for s in SITES])
def test_site_runs_at_its_recorded_pressure(key):
    r = solve(SITE[key].make_inputs(), default_params())
    assert r.running
    assert r.air_delivered_std > 0
    if SITE[key].measured.get("p_gauge") is not None:       # design studies have no record
        assert r.p_gauge == pytest.approx(SITE[key].measured["p_gauge"], rel=0.06)
    assert not any(f == "AIR_STARVED" for f, _ in r.failures)     # power target fits the air


def test_ainsworth_matches_its_record():
    """The one historical plant with water AND air on record; the choke limit is fitted to it."""
    s = SITE["ainsworth"]
    r = solve(s.make_inputs(), default_params())
    assert r.q_water == pytest.approx(s.measured["q_water"], rel=0.01)
    assert r.air_produced_std == pytest.approx(s.measured["air_std"], rel=0.10)
    assert r.efficiency_gross == pytest.approx(s.measured["efficiency"], abs=0.05)


def test_ragged_chutes_air_at_its_reported_efficiency():
    s = SITE["ragged_chutes"]
    r = solve(s.make_inputs(), default_params())
    assert r.air_produced_std == pytest.approx(s.measured["air_std"], rel=0.10)


def test_dynamic_earth_dissolves_little():
    """Millar expected about 1.5% of the air to dissolve at Dynamic Earth (k_L calibration)."""
    r = solve(SITE["dynamic_earth"].make_inputs(), default_params())
    assert 0.005 < r.dissolved_frac < 0.03
    assert r.q_water == pytest.approx(0.400, rel=0.01)       # the documented flow now passes


def test_pactola_design_study():
    """The saved sweep result: about 47 kW of air at about 58 psi (1,396 m up) from 10 cfs (10% of a 100 cfs river)."""
    r = solve(SITE["pactola"].make_inputs(), default_params())
    assert r.q_water == pytest.approx(10 * 0.3048 ** 3, rel=0.01)
    assert r.power_air == pytest.approx(47e3, rel=0.05)
    assert r.p_gauge == pytest.approx(58 * PSI, rel=0.05)
