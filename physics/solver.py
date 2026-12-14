"""Steady-state trompe model.

Geometry (elevations measured up from the chamber water surface):
  headrace surface at head_height, tailrace surface at tail_height, chamber at 0.

Physics:
  * Downcomer: 1-D march, about 200 slices. Each slice applies Boyle's law
    (isothermal), the drift-flux void fraction for downflow
    alpha = j_g / u_b with u_b = min(C0·j − v_rise, j) (bubbles never outrun the water),
    a rise speed that shrinks with the bubbles, Haaland friction with a homogeneous
    mixture, and rate-limited Henry's-law dissolution of O₂, N₂ and argon.
  * Chamber gas pressure = P_atm + ρ·g·H_d + riser losses (riser carries water
    only).
  * Operating water flow: the pressure at the bottom of the downcomer must
    equal the chamber pressure. If the pipe could take more than the supply,
    the level inside the downcomer drops (free-fall). If it can take less,
    the excess spills.
"""
import math
import time

from . import airline
from . import generator as gen
from . import properties as pr
from . import units as U
from .assumptions import default_params
from .failures import CATALOG, SEVERITY_RANK, q
from .model import Inputs, Results, sanitize

N_SEARCH = 30     # slices while searching (Heun: <0.1% of gauge vs converged)
N_FINAL = 120     # slices for the reported profile
P_MIN = 2000.0    # Pa floor to keep the math sane at absurd velocities
ENERGY_TOL = 0.05  # the power budget's closing term may dip this far below zero before MODEL_LIMIT warns


class _Ctx:
    def __init__(self, inp: Inputs, prm: dict):
        self.inp, self.p = inp, prm
        self.tw = max(inp.water_temp, 0.1)
        self.twk = self.tw + 273.15
        self.tak = inp.air_temp + 273.15
        self.rho = pr.water_density(self.tw)
        self.mu = pr.water_viscosity(self.tw)
        self.patm = pr.atm_pressure(inp.altitude) + inp.baro_offset
        # intake humidity: the vapour share of each free-air volume is not air (it condenses into the water)
        self.pv_in = min(inp.air_rh * pr.vapour_pressure(inp.air_temp), 0.5 * self.patm)
        self.pdry = self.patm - self.pv_in
        self.H = inp.head_height
        self.Hd = max(inp.tail_height, 0.0)
        self.D = inp.downcomer_d
        self.A = math.pi * self.D ** 2 / 4
        self.Dr = inp.riser_d
        self.Ar = math.pi * self.Dr ** 2 / 4
        self.k_gas = tuple(pr.henry(self.tw, g) for g, _ in pr.GASES)
        self.y_gas = tuple(y for _, y in pr.GASES)
        self.psat_w = pr.vapour_pressure(self.tw)   # bubbles are saturated with vapour at water temperature
        # rise speed of intake-size bubbles is v_gj; smaller bubbles rise slower (rigid-sphere drag)
        self.vt0 = pr.bubble_rise_speed(prm["bubble_d0"], self.rho, self.mu)
        self.q_stall = self.A * prm["v_gj"] / prm["C0"]
        self.q_hi = self.A * math.sqrt(2 * pr.G * max(self.H, 0.01))
        self.hmix = min(prm["mixhead_loss"], 0.5 * self.H)      # mixing-head loss (m), whenever air is drawn
        self.self_induct = prm["self_induct"] >= 0.5


def _riser(c: _Ctx, qw):
    """Chamber gas pressure needed to push qw up the riser. Returns (Pc, loss_Pa, f)."""
    vr = qw / c.Ar
    f = pr.friction_factor(c.rho * vr * c.Dr / c.mu, c.p["roughness"] / c.Dr)
    loss = (c.p["K_riser_in"] + f * c.Hd / c.Dr + c.p["K_exit"]) * 0.5 * c.rho * vr * vr
    return c.patm + c.rho * pr.G * c.Hd + loss, loss, f


def _rise(c: _Ctx, db):
    """Bubble rise speed (slip) at diameter db: v_gj at the intake size, scaled down by rigid-sphere
    drag as bubbles shrink, never above v_gj (large bubbles level off)."""
    vgj = c.p["v_gj"]
    if db <= 0 or c.vt0 <= 0:
        return vgj
    return vgj * min(1.0, pr.bubble_rise_speed(db, c.rho, c.mu) / c.vt0)


def _jg_cap(jw, C0, vgj, am):
    """Largest gas flux (m/s) that keeps the void fraction at or below am. Two limits: the drift-flux
    one, which disappears when am >= 1/C0 (void can never reach am), and the no-slip one (bubbles
    moving with the water), which always holds because bubbles never outrun the water."""
    base = C0 * jw - vgj
    if base <= 0:
        return 0.0
    cap = am * jw / (1 - am)
    if am * C0 < 1:
        cap = min(cap, am * base / (1 - am * C0))
    return cap


def _march(c: _Ctx, qw, delta, scale, n, record=False):
    p = c.p
    rho, g, R, T = c.rho, pr.G, pr.R, c.twk
    C0, vgj = p["C0"], p["v_gj"]
    jw = qw / c.A
    # mixing-head loss: below the head the water falls through a void before the bubbly column starts
    hm = c.hmix if (scale > 0 and c.inp.air_ratio > 0) else 0.0
    top = delta + hm
    L = max(c.H - top, 1e-6)
    dz = L / n
    if top > 0:
        # free-fall: the jet plunges onto the column's surface, which is open to the intake (atmosphere);
        # the entrance loss and velocity head are spent in the fall (power_freefall / power_mixhead)
        P = c.patm
    else:
        P = c.patm - (1 + p["K_in"]) * 0.5 * rho * jw * jw
    p_inlet = P
    P = max(P, P_MIN)
    psat = c.psat_w

    def p_gas(P):
        """Partial pressure of the air in a bubble (the rest is water vapour)."""
        return max(P - psat, 0.1 * P)

    n_req = scale * c.inp.air_ratio * qw * c.pdry / (R * c.tak)
    n_cap = _jg_cap(jw, C0, vgj, p["alpha_max"]) * c.A * p_gas(P) / (R * T)
    n_in = min(n_req, n_cap)

    ks, ng = c.k_gas, len(c.k_gas)
    nl = [n_in * y for y in c.y_gas]                                   # gas in bubbles, mol/s
    sat = p["inlet_sat"]
    p_dry_atm = c.patm - psat                                          # air above the river is saturated
    Cl = [k * p_dry_atm * y * sat for k, y in zip(ks, c.y_gas)]        # dissolved, mol/m³
    d0 = p["bubble_d0"]
    nb = (n_in * R * T / p_gas(P)) / (math.pi * d0 ** 3 / 6) if n_in > 0 else 0.0
    kL = p["k_L"]
    rr = p["roughness"] / c.D
    fric_int = 0.0
    transit = 0.0
    diss_ln = 0.0        # Σ (mol/s dissolved) · ln(P/P_atm): work spent on gas before it dissolved
    prof = {"z": [], "P": [], "alpha": [], "db": [], "ub": []} if record else None
    z = top

    def local(P, nt):
        """Local slice state and pressure gradient at pressure P with nt mol/s of air in bubbles."""
        Vg = nt * R * T / p_gas(P) if nt > 1e-12 else 0.0
        jg = Vg / c.A
        j = jw + jg
        db = (6 * Vg / (nb * math.pi)) ** (1 / 3) if (nb > 0 and Vg > 0) else 0.0
        ub = min(C0 * j - _rise(c, db), j)
        alpha = min(jg / ub, 0.95) if (jg > 0 and ub > 0) else 0.0
        rho_g = p_gas(P) * pr.M_AIR / (R * T)
        rho_m = (1 - alpha) * rho + alpha * rho_g
        Gm = rho * jw + rho_g * jg
        f = pr.friction_factor(rho * j * c.D / c.mu, rr)
        fr = f / (2 * c.D) * Gm * Gm / rho_m
        return alpha, ub, db, rho_m * g - fr, fr

    # Heun (2nd-order) march in pressure; dissolution uses the exact exponential
    # approach to saturation over each slice, evaluated at the slice-mid pressure.
    alpha, ub, db, dP1, fr1 = local(P, n_in)
    for i in range(n + 1):
        if record:
            prof["z"].append(z); prof["P"].append(P); prof["alpha"].append(alpha)
            prof["db"].append(db); prof["ub"].append(ub)
        if i == n:
            break
        nt = sum(nl)
        P_pred = max(P + dP1 * dz, P_MIN)
        if nt > 1e-12 and ub > 0 and kL > 0 and db > 0:
            P_mid = 0.5 * (P + P_pred)
            pg_mid = p_gas(P_mid)
            a = 6 * alpha / db                       # interface area per mixture volume
            # water gains kL·a·A·dz·(C* − C) mol/s over the slice: dC = kL·a·dz/jw · (C* − C)
            fac = 1 - math.exp(-kL * a * dz / jw)
            ln_mid = math.log(P_mid / c.patm)
            for k in range(ng):
                dn = (ks[k] * pg_mid * nl[k] / nt - Cl[k]) * qw * fac
                dn = max(min(dn, nl[k]), -Cl[k] * qw)
                nl[k] -= dn
                Cl[k] += dn / qw
                diss_ln += dn * ln_mid
            nt = sum(nl)
        a2, ub2, db2, dP2, fr2 = local(P_pred, nt)
        if ub > 0 and ub2 > 0 and nt > 1e-12:
            transit += 0.5 * (1 / ub + 1 / ub2) * dz
        P = max(P + 0.5 * (dP1 + dP2) * dz, P_MIN)
        fric_int += 0.5 * (fr1 + fr2) * dz
        z += dz
        alpha, ub, db, dP1, fr1 = local(P, nt)

    return {"P_end": P, "p_inlet": p_inlet, "n_req": n_req, "n_cap": n_cap, "n_in": n_in,
            "n_gas": nl, "n_end": sum(nl), "db_end": db, "diss_ln": diss_ln,
            "fric_dp": fric_int, "transit": transit, "prof": prof, "jw": jw, "hmix": hm}


def _resid(c, qw, delta=0.0, scale=1.0, n=N_SEARCH):
    return _march(c, qw, delta, scale, n)["P_end"] - _riser(c, qw)[0]


def _bisect(fn, lo, hi, iters=40):
    flo = fn(lo)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        fm = fn(mid)
        if (fm >= 0) == (flo >= 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _capacity(c, scale):
    """Largest water flow the pipes can pass (the stable, friction-limited root)."""
    lo = c.q_stall * 1.02 if scale > 0 else c.q_hi * 1e-5
    hi = c.q_hi
    if lo >= hi:
        return None
    N = 28
    qs = [lo * (hi / lo) ** (i / (N - 1)) for i in range(N)]
    rs = [_resid(c, q, 0.0, scale) for q in qs]
    idx = None
    for i in range(N - 1):
        if rs[i] >= 0 > rs[i + 1]:
            idx = i
    if idx is None:
        return hi if rs[-1] >= 0 else None
    return _bisect(lambda q: _resid(c, q, 0.0, scale), qs[idx], qs[idx + 1], 32)


def _free_fall(c, qw, scale):
    if _resid(c, qw, 0.0, scale) <= 0:
        return 0.0
    return _bisect(lambda d: _resid(c, qw, d, scale), 0.0, c.H * 0.999, 32)


def solve(inp: Inputs, prm: dict | None = None) -> Results:
    """Pure function: (inputs, params) -> Results. Three stages:
    1. operating point (how much water flows, how much air is swallowed),
    2. accounting (air, power budget, speeds, delivery),
    3. diagnosis (failure / state checks)."""
    t0 = time.perf_counter()
    prm = {**default_params(), **(prm or {})}
    inp, notes = sanitize(inp)
    c = _Ctx(inp, prm)
    r = Results(p_atm=c.patm, p_chamber=c.patm, q_supply=inp.water_supply, q_river=inp.river_flow,
                air_ratio_req=inp.air_ratio, q_stall=c.q_stall, input_notes=notes)
    r.head_net = c.H - c.Hd

    op = _operating_point(c, r.failures)
    m = _account(c, r, *op) if op is not None else None
    _diagnose(c, r, op, m)

    r.worst = max((CATALOG[f[0]].severity for f in r.failures),
                  key=lambda s: SEVERITY_RANK[s], default="")
    r.running = r.air_produced > 0 and r.worst != "FAIL"
    r.solve_ms = (time.perf_counter() - t0) * 1000
    return r


def _operating_point(c: _Ctx, fails):
    """Returns (qw, delta, scale) or None when nothing can flow."""
    inp = c.inp
    if c.H <= 0.05 or c.H - c.Hd <= 0.01 or inp.water_supply <= 0:
        fails.append(("NO_HEAD", "The tailrace is at or above the headrace." if c.H - c.Hd <= 0.01
                      else "No water is diverted to the trompe." if inp.water_supply <= 0
                      else "There is no fall."))
        return None
    q_cap0 = _capacity(c, 0.0)
    if q_cap0 is None:
        fails.append(("NO_HEAD", "Pipe losses eat the whole fall."))
        return None

    air_on = inp.air_ratio > 0
    supply = inp.water_supply
    if not air_on:
        qw = min(supply, q_cap0)
        return qw, (_free_fall(c, qw, 0.0) if qw < q_cap0 else 0.0), 0.0

    if supply <= c.q_stall * 1.02:
        fails.append(("BUBBLE_STALL", f"Water moves down at {q('velocity', supply / c.A)}; "
                      f"bubbles need more than {q('velocity', c.q_stall * 1.02 / c.A)}."))
        qw = min(supply, q_cap0)
        return qw, (_free_fall(c, qw, 0.0) if qw < q_cap0 else 0.0), 0.0

    if _resid(c, supply, 0.0, 1.0) >= 0:
        # The whole supply passes with all the air the intake allows (valve or choke limit);
        # any spare head becomes free-fall.
        return supply, _free_fall(c, supply, 1.0), 1.0

    if c.self_induct:
        return _self_induct(c, fails, supply, q_cap0)

    # The supply can't pass with all the air. Two ways the trompe can settle:
    #   full:   keep the full air ratio and pass less water (the rest spills)
    #   reject: pass the water but swallow only part of the air
    # Assumption (operating_point): it settles wherever it swallows the most air.
    cands = []
    q_cap = _capacity(c, 1.0)
    if q_cap is not None and q_cap < supply:
        mc = _march(c, q_cap, 0.0, 1.0, N_SEARCH)
        if mc["n_req"] <= mc["n_cap"] * 1.001:
            # only a real "full air" state: if the intake chokes there it rejects air anyway, and a
            # trickle of water just above the stall speed is not how a choked trompe settles
            cands.append((q_cap, 1.0))
    qb = min(supply, q_cap0)
    sb = 0.0 if qb >= q_cap0 * 0.999 else _bisect(lambda s: _resid(c, qb, 0.0, s), 0.0, 1.0, 32)
    cands.append((qb, sb))
    qw, scale = max(cands, key=lambda cs: _march(c, cs[0], 0.0, cs[1], N_SEARCH)["n_in"])
    if scale < 0.02:
        scale = 0.0
        fails.append(("AIR_BOUND", "The column can't carry any air against the back-pressure."))
    elif scale < 0.999:
        fails.append(("AIR_REJECTED", f"Only {scale * 100:.0f}% of the offered air is swallowed."))
    return qw, 0.0, scale


def _air_balance(c: _Ctx, qw):
    """Share of the intake limit (0..1) the column can carry at water flow qw with no free-fall."""
    if _resid(c, qw, 0.0, 1.0) >= 0:
        return 1.0
    if _resid(c, qw, 0.0, 1e-6) < 0:        # can't even pay for the mixing-head loss
        return 0.0
    return _bisect(lambda s: _resid(c, qw, 0.0, s), 1e-6, 1.0, 28)


def _self_induct(c: _Ctx, fails, supply, q_cap0):
    """Self-inducting intake: the air drawn is whatever balances the column against the riser."""
    if supply <= q_cap0:
        # the pipes take the whole supply; the intake draws air until the column balances
        qw, scale = supply, _air_balance(c, supply)
    else:
        # the headrace spills; settle at the water flow that draws the most air (assumption operating_point)
        # below q_cap(1) the intake limit leaves spare head, so more water would flow in: not a balance
        q1 = _capacity(c, 1.0)
        lo = max(c.q_stall * 1.02, q1 or 0.0)
        if lo >= q_cap0:
            lo = c.q_stall * 1.02
        n_in = lambda q: _march(c, q, 0.0, _air_balance(c, q), N_SEARCH)["n_in"]
        qs = [lo + (q_cap0 - lo) * i / 8 for i in range(9)]
        k = max(range(len(qs)), key=lambda i: n_in(qs[i]))
        a, b = qs[max(k - 1, 0)], qs[min(k + 1, len(qs) - 1)]
        gr = (math.sqrt(5) - 1) / 2
        x1, x2 = b - gr * (b - a), a + gr * (b - a)
        f1, f2 = n_in(x1), n_in(x2)
        for _ in range(10):
            if f1 < f2:
                a, x1, f1 = x1, x2, f2
                x2 = a + gr * (b - a)
                f2 = n_in(x2)
            else:
                b, x2, f2 = x2, x1, f1
                x1 = b - gr * (b - a)
                f1 = n_in(x1)
        qw = x1 if f1 >= f2 else x2
        scale = _air_balance(c, qw)
    if scale * c.inp.air_ratio < 0.01:          # under 1% air: nothing worth calling air
        fails.append(("AIR_BOUND", "The column can't carry any air against the back-pressure."))
        return qw, _free_fall(c, qw, 0.0), 0.0
    return qw, 0.0, scale


def _account(c: _Ctx, r: Results, qw, delta, scale):
    inp, prm = c.inp, c.p
    m = _march(c, qw, delta, scale, N_FINAL, record=True)
    pc, riser_loss, fr_r = _riser(c, qw)
    r.q_water, r.free_fall, r.profile = qw, delta, m["prof"]
    r.q_overflow = max(inp.water_supply - qw, 0.0)
    r.p_chamber, r.p_gauge, r.p_inlet = pc, pc - c.patm, m["p_inlet"]
    # self-check: how well the reported (fine) solution closes the pressure balance
    r.residual = (m["P_end"] - pc) / max(pc - c.patm, 1000.0)
    R, Tw = pr.R, c.twk

    # air accounting (mol/s); every mole is tracked: in = out + dissolved + separation losses
    n_in, n_end = m["n_in"], m["n_end"]
    r.air_in = n_in * R * c.tak / c.pdry
    r.air_ratio_eff = r.air_in / qw if qw > 0 else 0.0
    r.dissolved_frac = (1 - n_end / n_in) if n_in > 0 else 0.0
    r.o2_frac = m["n_gas"][0] / n_end if n_end > 0 else pr.Y_O2

    # chamber separation (horizontal cylinder; chamber_fill is the share of its cross-section holding water)
    fill = prm["chamber_fill"]
    a_w = fill * math.pi * inp.chamber_d ** 2 / 4
    depth = pr.segment_depth(fill) * inp.chamber_d
    transit_ch = inp.chamber_len / (qw / a_w) if qw > 0 else 1e9
    v_sep = _rise(c, m["db_end"])                   # bubbles reach the chamber shrunk, so they rise slower
    r.carry_under_frac = max(0.0, 1 - transit_ch * v_sep / depth) if n_end > 0 else 0.0
    n_out = n_end * (1 - prm["detrain"]) * (1 - r.carry_under_frac)
    r.air_produced = n_out * R * c.tak / c.pdry

    # power budget (W); "other" is the closing term = bubble slip and mixing dissipation
    lnr = math.log(pc / c.patm) if pc > c.patm else 0.0
    jw, vr = m["jw"], qw / c.Ar
    r.power_water = c.rho * pr.G * qw * r.head_net
    r.power_air = n_out * R * Tw * lnr
    r.power_fric_down = qw * m["fric_dp"]
    r.power_fric_riser = qw * fr_r * c.Hd / c.Dr * 0.5 * c.rho * vr * vr
    hm = r.mixhead_loss = m["hmix"]
    k_down = 0.0 if delta + hm > 0 else 1 + prm["K_in"]   # with free-fall the entrance loss is part of the fall
    r.power_minor = qw * (k_down * 0.5 * c.rho * jw * jw
                          + (prm["K_riser_in"] + prm["K_exit"]) * 0.5 * c.rho * vr * vr)
    r.power_freefall = c.rho * pr.G * qw * delta
    r.power_mixhead = c.rho * pr.G * qw * hm
    r.power_dissolved = m["diss_ln"] * R * Tw       # each mole charged only up to the depth it dissolved at
    r.power_separation = (n_end - n_out) * R * Tw * lnr
    r.power_other = r.power_water - (r.power_air + r.power_fric_down + r.power_fric_riser + r.power_minor
                                     + r.power_freefall + r.power_mixhead + r.power_dissolved
                                     + r.power_separation)
    r.efficiency = r.power_air / r.power_water if r.power_water > 0 else 0.0
    _guard(r)
    # the same air had none of it dissolved: how historical tests usually reported efficiency
    gross = n_in * (1 - prm["detrain"]) * (1 - r.carry_under_frac) * R * Tw * lnr
    r.efficiency_gross = min(max(gross / r.power_water, r.efficiency), 1.0) if r.power_water > 0 else 0.0
    n_out = r.air_produced * c.pdry / (R * c.tak)    # after any cap
    r.electric_equiv = r.power_air / prm["electric_eff"]

    # velocities
    prof = m["prof"]
    r.v_water_down, r.v_riser = jw, vr
    if prof["z"]:
        r.v_bubble_top, r.v_bubble_bottom = prof["ub"][0], prof["ub"][-1]
        r.void_top = prof["alpha"][0]
        r.v_mix_top = jw + (prof["alpha"][0] * prof["ub"][0] if n_in > 0 else 0.0)
    r.transit_time = m["transit"]

    # standard air: same dry air at P_STD and the chosen standard temperature
    r.std_factor = (c.pdry / U.P_STD) * ((prm["std_temp"] + 273.15) / c.tak)
    r.air_produced_std = r.air_produced * r.std_factor

    # delivery: the generator draws the air it needs for the power target
    dem = r.air_demand = _air_for_target(c, r)
    r.air_delivered = min(dem, r.air_produced)
    r.air_blowoff = max(r.air_produced - dem, 0.0)
    r.air_deficit = max(dem - r.air_produced, 0.0)
    v_pocket = math.pi * inp.chamber_d ** 2 / 4 * inp.chamber_len * (1 - fill)
    psat_w = c.psat_w
    r.storage_free = v_pocket * max(pc - psat_w, 0.0) / c.pdry * (c.tak / Tw)
    r.drain_time = r.storage_free / r.air_deficit if r.air_deficit > 0 else None

    r.air_delivered_std = r.air_delivered * r.std_factor

    # humidity: chamber gas is saturated at water temperature and chamber pressure
    pv_atm = psat_w * c.patm / pc                     # vapour partial pressure once expanded to atmosphere
    r.dew_point_pressure = c.tw
    r.dew_point_atm = pr.dew_or_frost_point(pv_atm)
    r.rh_expanded = min(pv_atm / pr.vapour_pressure(inp.air_temp), 1.0)
    x_in = c.pv_in / c.pdry                           # mol vapour per mol dry air
    x_out = psat_w / max(pc - psat_w, 1.0)
    r.moisture_removed = (n_in * x_in - n_out * x_out) * pr.M_H2O
    _generator(c, r)
    return m


def _guard(r: Results):
    """Physical-limit check on the results. A trompe can't make more compressed-air power than the
    water gives, or a negative airflow; if the model ever says so, cap the numbers and warn.
    Fills r.capped with what was wrong (reported as MODEL_LIMIT)."""
    capped = r.capped
    flows = ("air_in", "air_produced")
    bad = [k for k in flows + ("power_air", "power_water", "efficiency", "power_other")
           if not math.isfinite(getattr(r, k))]
    if bad:
        capped.append("non-numeric result (" + ", ".join(bad) + ")")
        for k in bad:
            setattr(r, k, 0.0)
    neg = [k for k in flows if getattr(r, k) < 0]
    if neg or r.power_air < 0:
        capped.append("negative airflow")
        for k in flows:
            setattr(r, k, max(getattr(r, k), 0.0))
        r.power_air = max(r.power_air, 0.0)
    if r.power_water > 0 and r.power_air > r.power_water:
        capped.append(f"efficiency {r.power_air / r.power_water * 100:.0f}%")
        k = r.power_water / r.power_air
        r.air_produced *= k
        r.power_air = r.power_water
    if r.power_water > 0 and r.power_other < -ENERGY_TOL * r.power_water:
        capped.append(f"energy budget short by {-r.power_other / r.power_water * 100:.0f}% of the water power")
    r.efficiency = min(max(r.power_air / r.power_water, 0.0), 1.0) if r.power_water > 0 else 0.0


N_LINE_SEARCH = 12      # air-line slices while searching for the air a power target needs


def _gen_power(c: _Ctx, m_dot, n=airline.N_SLICES):
    """(line, estimate or None) for m_dot kg/s of dry air through the line and generator."""
    prm, inp = c.p, c.inp
    # the chamber air is at water temperature; the line trades heat with the outside air
    line = airline.march(m_dot, c.pc, c.tw, inp.air_temp, inp.air_line_len, inp.air_line_d,
                         prm["roughness"], prm["line_U"], prm["line_K"], p_floor=c.patm, n=n)
    if not line.ok or line.p_out <= c.patm:
        return line, None
    try:
        g = gen.estimate(mass_flow=m_dot, p_in_abs=line.p_out, t_in_c=line.t_out_c, p_out_abs=c.patm,
                         expander_eff=prm["expander_eff"], generator_eff=prm["generator_eff"],
                         electrical_eff=prm["electrical_eff"], duration_s=prm["gen_duration"])
    except gen.GeneratorInputError:
        return line, None
    return line, g


def _air_for_target(c: _Ctx, r: Results):
    """Free air (m³/s) the generator needs to make the power target after the air line.
    Power rises with flow until line losses take over, so: find the line's carrying limit, the
    flow that gives the most power below it, then bisect the rising side for the target.
    If the target is above that peak the line limits it: draw the peak flow (r.power_line_max)."""
    target = r.power_target = c.inp.power_target
    if target <= 0 or r.p_chamber <= c.patm * 1.001 or r.std_factor <= 0:
        return 0.0
    c.pc = r.p_chamber
    kg_per_free = r.std_factor * U.P_STD / (gen.R_AIR * (c.p["std_temp"] + 273.15))   # kg per m³ free air
    power = lambda m: (lambda g: g.power_electric if g else 0.0)(_gen_power(c, m, N_LINE_SEARCH)[1])
    ok = lambda m: _gen_power(c, m, N_LINE_SEARCH)[1] is not None
    # an upper bound: Mach 0.5 already at the chamber end, so the line can't carry it
    t_in = c.tw + 273.15
    A = math.pi * c.inp.air_line_d ** 2 / 4
    m_hi = airline.MACH_LIMIT * math.sqrt(gen.GAMMA_AIR * gen.R_AIR * t_in) * r.p_chamber / (gen.R_AIR * t_in) * A
    lo, hi = 0.0, m_hi
    for _ in range(40):                       # carrying limit
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if ok(mid) else (lo, mid)
    m_cap = lo
    gr = (math.sqrt(5) - 1) / 2                # golden-section search for the power peak in (0, m_cap]
    a, b = 0.0, m_cap
    x1, x2 = b - gr * (b - a), a + gr * (b - a)
    f1, f2 = power(x1), power(x2)
    for _ in range(40):
        if f1 < f2:
            a, x1, f1 = x1, x2, f2
            x2 = a + gr * (b - a)
            f2 = power(x2)
        else:
            b, x2, f2 = x2, x1, f1
            x1 = b - gr * (b - a)
            f1 = power(x1)
    m_peak, p_peak = (x1, f1) if f1 >= f2 else (x2, f2)
    if p_peak <= 0:
        return 0.0
    if target >= p_peak:
        r.power_line_max = p_peak
        m_req = m_peak
    else:
        lo, hi = 0.0, m_peak
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if power(mid) < target else (lo, mid)
        m_req = hi
    return m_req / kg_per_free


def _generator(c: _Ctx, r: Results):
    """Air line, then electricity from the delivered air (estimate). Reads the airflow; never changes it."""
    prm, inp = c.p, c.inp
    if r.air_delivered_std <= 0:
        r.gen_note = "No air delivered to the generator."
        return
    m_dot = gen.std_flow_to_mass(r.air_delivered_std, gen.StandardRef(U.P_STD, prm["std_temp"]))
    c.pc = r.p_chamber
    line, g = _gen_power(c, m_dot)
    r.airline = line
    if not line.ok:
        r.gen_note = f"The air line can't carry the air: {line.reason}."
        return
    if g is None:
        r.gen_note = "No pressure is left at the end of the air line."
        return
    r.generator = g
    # moisture: saturated at water temperature in the chamber; any cooling in the line condenses some out
    dp_line = min(c.tw, line.t_out_c)
    r.gen_exhaust_dew = pr.dew_point(pr.vapour_pressure(dp_line) * g.p_out / g.p_in)


def _diagnose(c: _Ctx, r: Results, op, m):
    """Every state/failure check in one place. Each id must exist in failures.CATALOG."""
    inp, fails = c.inp, r.failures
    if inp.water_temp < 1.0:
        fails.append(("ICE", f"Water at {q('temp', inp.water_temp)}."))
    elif inp.water_temp > 25.0:
        fails.append(("WARM_WATER", f"Water at {q('temp', inp.water_temp)}."))
    r.q_bypass = max(inp.river_flow - r.q_water, 0.0)
    if inp.river_flow > 0 and r.q_bypass < c.p["min_bypass"] * inp.river_flow:
        fails.append(("DRY_RIVER", f"Only {r.q_bypass / inp.river_flow * 100:.0f}% "
                      f"({q('flow', r.q_bypass)}) is left in the river between intake and tailrace."))
    if op is None:
        r.p_chamber = c.patm + c.rho * pr.G * c.Hd
        r.p_gauge = r.p_chamber - c.patm
        return
    qw, delta, scale = op
    air_on = inp.air_ratio > 0
    supply, dem = inp.water_supply, r.air_demand

    if not air_on:
        fails.append(("NO_AIR", "The air intake is set to zero."))
    choked = air_on and scale == 1.0 and m["n_req"] > m["n_cap"] * 1.001 and m["n_cap"] > 0
    if choked:
        lead = (f"The column could take more air, but the intake chokes at {r.air_ratio_eff * 100:.1f}% "
                f"of the water flow" if c.self_induct else
                f"You feed air at {inp.air_ratio * 100:.0f}% of the water flow; the intake chokes above "
                f"{r.air_ratio_eff * 100:.1f}%")
        fails.append(("INLET_CHOKE", lead + "."))
    if delta > 0.05 * c.H:
        why = ""
        if c.self_induct and air_on:
            why = (" The intake chokes before it can draw enough air to use the head." if choked else
                   f" The air-intake limit ({inp.air_ratio * 100:.0f}% of the water) stops it drawing more air.")
        fails.append(("FREE_FALL", f"Water free-falls {q('length_f', delta)} inside the downcomer.{why}"))
    if r.mixhead_loss > 0 and r.head_net > 0 and r.mixhead_loss > 0.10 * r.head_net:
        fails.append(("DETRAINMENT", f"The mixing head loses {q('length_f', r.mixhead_loss)} of your "
                      f"{q('length_f', r.head_net)} fall ({r.mixhead_loss / r.head_net * 100:.0f}%)."))
    if r.q_overflow > 1e-6 and r.q_overflow > 0.001 * supply:
        fails.append(("SPILLWAY", f"{r.q_overflow / supply * 100:.0f}% of the supply spills unused."))
    fric = r.power_fric_down + r.power_fric_riser
    if r.power_water > 0 and fric / r.power_water > 0.30:
        fails.append(("HIGH_FRICTION", f"Friction eats {fric / r.power_water * 100:.0f}% of the water power."))
    p_low = min([m["p_inlet"]] + m["prof"]["P"])
    if p_low < c.patm / 3:
        where = "Intake" if p_low == m["p_inlet"] else "Lowest downcomer"
        fails.append(("CAVITATION", f"{where} pressure {q('pressure_abs', p_low)}." if p_low > P_MIN else
                      "Suction in the downcomer would reach a perfect vacuum. Real flow chokes here; "
                      "the numbers past this point are unreliable."))
    if r.carry_under_frac > 0.02:
        fails.append(("CARRY_UNDER", f"{r.carry_under_frac * 100:.0f}% of the air is swept up the riser."))
    if r.dissolved_frac > 0.20:
        fails.append(("FIZZY_TAILRACE", f"{r.dissolved_frac * 100:.0f}% of the air dissolves and is lost."))
    if r.air_produced > 0 and r.air_deficit > 0.001 * dem:
        t = f" Storage lasts {r.drain_time / 60:.1f} min." if r.drain_time else ""
        made = f", enough for {q('power_e', r.generator.power_electric)}" if r.generator else ""
        fails.append(("AIR_STARVED", f"{q('power_e', r.power_target)} needs {q('airflow', dem)}; the trompe makes "
                      f"{q('airflow', r.air_produced)}{made}.{t}"))
    if r.air_blowoff > 0.001 * max(r.air_produced, 1e-9) and r.air_produced > 0:
        fails.append(("BLOW_OFF", f"{r.air_blowoff / r.air_produced * 100:.0f}% of the air vents."))
    if r.air_delivered > 0 and inp.air_temp < r.dew_point_pressure - 0.5:
        frz = " Below freezing it turns to ice and can block the line." if inp.air_temp < 0 else ""
        fails.append(("LINE_CONDENSATE", f"The air line at {q('temp', inp.air_temp)} is colder than the air's "
                      f"pressure dew point ({q('temp', r.dew_point_pressure)}).{frz}"))
    if r.p_gauge < 10000 and air_on:
        fails.append(("NO_PRESSURE", f"Only {q('pressure', r.p_gauge)}."))
    line, g = r.airline, r.generator
    if r.power_line_max is not None and r.air_deficit <= 0.001 * dem:
        fails.append(("AIR_LINE_CHOKED", f"{q('length', inp.air_line_len)} of {q('diameter', inp.air_line_d)} line "
                      f"can deliver at most {q('power_e', r.power_line_max)} of the "
                      f"{q('power_e', r.power_target)} target."))
    elif line is not None and not line.ok:
        fails.append(("AIR_LINE_CHOKED", f"Over {q('length', inp.air_line_len)} of {q('diameter', inp.air_line_d)} "
                      f"line {line.reason}."))
    elif line is not None and r.p_gauge > 0 and line.dp > 0.10 * r.p_gauge:
        fails.append(("AIR_LINE_LOSS", f"The line loses {q('dpressure', line.dp)} "
                      f"({line.dp / r.p_gauge * 100:.0f}% of the chamber pressure)."))
    if g is not None and g.power_electric > 0 and g.t_out_c < 0 and g.t_out_c < r.gen_exhaust_dew:
        fails.append(("EXPANDER_FROST", f"Exhaust at {q('temp', g.t_out_c)}, below its dew point "
                      f"({q('temp', r.gen_exhaust_dew)})."))
    if r.capped:
        fails.append(("MODEL_LIMIT", "Capped: " + "; ".join(r.capped) + ". Check the ADVANCED settings."))
    if r.air_produced > 0 and r.efficiency < 0.25:
        fails.append(("LOW_EFFICIENCY", f"{r.efficiency * 100:.0f}% of the water power becomes compressed air."))
