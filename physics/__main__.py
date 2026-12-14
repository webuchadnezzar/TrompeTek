"""CLI: python -m physics [--metric] [--failures] [--bench]"""
import sys
import time

from . import Inputs, solve, CATALOG
from . import units as U
from .failures import to_markdown, render


def _generator_rows(r, f):
    g = r.generator
    if g is None:
        return [("Generator (ESTIMATE)", r.gen_note or "none")]
    return [
        ("Power target", f("power_e", r.power_target)),
        ("Generator output (ESTIMATE)", f("power_e", g.power_electric)),
        (f"Energy over {g.duration_s / 3600:,.0f} h", f("energy", g.energy_j)),
        ("  air through expander", f"{f('mass_flow', g.mass_flow)} = {f('airflow_std', r.air_delivered_std, 1)}"),
        ("  inlet / exhaust", f"{f('pressure_abs', g.p_in)} / {f('pressure_abs', g.p_out)} "
                              f"(ratio {g.pressure_ratio:.2f})"),
        ("  inlet / exhaust temp", f"{f('temp', g.t_in_c)} / {f('temp', g.t_out_c)}"),
        ("  efficiencies exp/gen/elec", f"{g.expander_eff:.2f} / {g.generator_eff:.2f} / {g.electrical_eff:.2f}"),
    ]


def report(system="imperial"):
    r = solve(Inputs())
    f = lambda k, v, d=None: U.fmt(k, v, system, d)
    rows = [
        ("Air pressure", f("pressure", r.p_gauge)),
        ("Water used", f("flow", r.q_water)),
        ("Air swallowed (% of water)", f"{r.air_ratio_eff * 100:.1f} %"),
        ("Air produced", f("airflow", r.air_produced)),
        ("Air produced (standard)", f("airflow_std", r.air_produced_std, 1)),
        ("Air delivered", f("airflow", r.air_delivered)),
        ("Efficiency", f"{r.efficiency * 100:.1f} % ({r.efficiency_gross * 100:.1f} % if none dissolved)"),
        ("Water power", f("power", r.power_water)),
        ("Air power (isothermal)", f("power", r.power_air)),
        ("Electric equivalent", f("power", r.electric_equiv)),
        *_generator_rows(r, f),
        ("Downcomer water speed", f("velocity", r.v_water_down)),
        ("Void at intake", f"{r.void_top * 100:.0f} %"),
        ("Bubble speed top/bottom", f"{f('velocity', r.v_bubble_top)} / {f('velocity', r.v_bubble_bottom)}"),
        ("Air dissolved", f"{r.dissolved_frac * 100:.1f} %"),
        ("O2 in delivered air", f"{r.o2_frac * 100:.2f} %"),
        ("Pressure dew point", f("temp", r.dew_point_pressure)),
        ("Dew point at 1 atm", f("temp", r.dew_point_atm)),
        ("RH expanded at air temp", f"{r.rh_expanded * 100:.0f} %"),
        ("Moisture removed", f("liquid_day", r.moisture_removed / 1000.0)),
        ("Free-fall in downcomer", f("length_f", r.free_fall)),
        ("Spilled", f("flow", r.q_overflow)),
        ("Solve time", f"{r.solve_ms:.1f} ms"),
    ]
    for k, v in rows:
        print(f"{k:.<30} {v}")
    for fid, detail in r.failures:
        print(f"[{CATALOG[fid].severity}] {CATALOG[fid].title}: {render(detail, system)}")


if __name__ == "__main__":
    if "--failures" in sys.argv:
        print(to_markdown(), end="")
    elif "--bench" in sys.argv:
        t = time.perf_counter()
        for _ in range(50):
            solve(Inputs())
        print(f"{(time.perf_counter() - t) / 50 * 1000:.1f} ms per solve")
    else:
        report("metric" if "--metric" in sys.argv else "imperial")
