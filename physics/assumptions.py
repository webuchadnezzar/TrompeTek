"""Every assumption the model makes, in one place.

The game renders this list as-is (press A), so nothing is hidden.
Numeric assumptions with adjustable=True also appear on the ADVANCED page.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Assumption:
    key: str
    label: str
    note: str
    value: float | None = None      # None = structural assumption (no number)
    kind: str = "ratio"             # display kind (see units.py)
    adjustable: bool = False
    uncertain: bool = False
    lo: float | None = None
    hi: float | None = None
    step: float | None = None       # SI step for the ADVANCED page
    choices: tuple | None = None    # fixed values to cycle through instead of a step


ASSUMPTIONS = [
    # ---- tunable numbers -------------------------------------------------
    Assumption("bubble_d0", "Bubble size at intake",
               "All bubbles start this size and shrink by Boyle's law and by dissolving (no merging).",
               0.003, "mm", True, True, 0.0005, 0.02, 0.0005),
    Assumption("v_gj", "Bubble rise speed (slip)",
               "How fast an intake-size bubble rises through still water. Water must go down faster than this. "
               "Bubbles shrink on the way down and smaller ones rise slower: the speed is scaled by rigid-sphere "
               "drag (Haider & Levenspiel 1989; river water's surfactants stop the bubble surface slipping), "
               "never above this value. The chamber's separation uses the shrunk size too. "
               "Crowding of bubbles (swarm effect) is ignored.",
               0.25, "velocity", True, False, 0.10, 0.50, 0.01),
    Assumption("C0", "Drift-flux distribution coefficient",
               "Bubbles crowd the fast pipe centre. 1.0 = evenly spread; 1.1–1.2 typical. Bubbles are never "
               "allowed to move down faster than the water around them (at high void the flow becomes no-slip).",
               1.1, "ratio", True, False, 1.0, 1.5, 0.02),
    Assumption("alpha_max", "Choke limit (void fraction at intake)",
               "Above this share of air, bubbles merge into slugs that rise back out. "
               "Stands in for a coalescence model. Applied at the intake, where the void is largest. "
               "55% is fitted to Ainsworth (1898), the one historical plant with both water and air on record "
               "(1.9 m³/s → 4,667 scfm at 87 psi): the model then draws 4,470 scfm. 40% (the old value) "
               "could not reproduce any of the big historical plants.",
               0.55, "percent", True, True, 0.10, 0.70, 0.01),
    Assumption("self_induct", "Self-inducting intake",
               "ON: like a real trompe, the intake draws whatever air balances the column against the riser, "
               "up to the air-intake limit (a valve) and the choke limit. Spare head only becomes free-fall "
               "when one of those limits stops it drawing more. OFF: the air ratio is fed exactly, as if "
               "blown in, and any spare head free-falls.",
               1.0, "onoff", True, False, 0.0, 1.0, choices=(0.0, 1.0)),
    Assumption("mixhead_loss", "Mixing-head loss",
               "Head lost just below the mixing head: bubbles merge into a void, the water free-falls through "
               "it and air is drawn back in before compression starts. 0.9 m was measured at Dynamic Earth "
               "(2017) with a Taylor-style head, in every test; a better in-line mixer lost less (about 10 "
               "points of efficiency better). Applied whenever air is drawn, capped at half the downcomer.",
               0.9, "length_f", True, True, 0.0, 5.0, 0.1),
    Assumption("roughness", "Pipe wall roughness",
               "Commercial steel. Concrete ~0.3–3 mm, plastic ~0.0015 mm.",
               4.5e-5, "rough", True, False, 0.0, 0.003, 0.00001),
    Assumption("k_L", "Gas dissolving rate (mass-transfer coeff.)",
               "How quickly bubble gas dissolves into the water. Largest single uncertainty in the model. "
               "0.1 mm/s makes Dynamic Earth lose about 1.7% of its air (Millar expected about 1.5%); the "
               "historical plants then lose 3–9%, inside the 3–27% their yields suggest.",
               1.0e-4, "kl", True, True, 0.0, 0.002, 0.00005),
    Assumption("K_in", "Downcomer entrance loss coefficient",
               "Velocity heads lost entering the downcomer (0.5 = square edge, 0.05 = bell mouth).",
               0.5, "ratio", True, False, 0.0, 2.0, 0.05),
    Assumption("K_riser_in", "Riser entrance loss coefficient",
               "Velocity heads lost entering the riser from the chamber.",
               0.5, "ratio", True, False, 0.0, 2.0, 0.05),
    Assumption("K_exit", "Exit loss coefficient",
               "Kinetic energy of water leaving a pipe is lost (1.0 = all of it).",
               1.0, "ratio", False),
    Assumption("detrain", "Separation loss",
               "Share of the air reaching the chamber that never makes it into the air pocket.",
               0.02, "percent", True, True, 0.0, 0.30, 0.01),
    Assumption("chamber_fill", "Chamber water fill",
               "Share of the horizontal cylinder's cross-section (and volume) holding water; the rest is the air "
               "pocket. The water depth for bubble separation comes from the circular segment (50% = half the "
               "diameter, 20% = about a quarter).",
               0.5, "percent", True, False, 0.2, 0.8, 0.05),
    Assumption("electric_eff", "Electric compressor reference efficiency",
               "Typical screw compressor, isothermal basis. Used only for the "
               "'electric equivalent' readout.",
               0.55, "percent", False),
    Assumption("min_bypass", "Min river left in bypass",
               "Below this share of the river flow the reach between intake and tailrace is flagged as "
               "dewatered. 10% follows Tennant (1976), a rule of thumb for bare short-term survival of "
               "aquatic life; real limits are set by your water permit.",
               0.10, "percent", True, True, 0.0, 0.5, 0.01),
    Assumption("std_temp", "Standard air temperature (scfm)",
               "scfm counts dry air at 14.696 psia (101.325 kPa) and this temperature. 68 °F (20 °C) is the "
               "CAGI/ASME convention used on most US compressor and tool sheets; some industries use 60 °F; "
               "'normal' Nm³ uses 0 °C. ASME adds 36% RH, which changes the figure by under 1%.",
               20.0, "temp", True, False, 0.0, 20.0, choices=(0.0, 15.0 + 5 / 9, 20.0)),
    Assumption("inlet_sat", "Inflow gas saturation",
               "Incoming water already holds this share of the air it can hold at atmospheric pressure. "
               "Streams below falls and rapids can be supersaturated (over 100%); water drawn from deep "
               "reservoirs or groundwater can be well under. Lower means more of the air dissolves.",
               1.0, "percent", True, True, 0.5, 1.3, 0.05),
    # ---- air line and generator (compressed air -> electricity; estimate) --
    Assumption("line_U", "Air line heat transfer (U)",
               "How fast the air in the line trades heat with its surroundings, per m² of pipe wall. "
               "0 = perfectly insulated; bare steel in still air ~5; wind or rain ~10–25.",
               5.0, "htc", True, True, 0.0, 50.0, 0.5),
    Assumption("line_K", "Air line fittings loss",
               "Velocity heads lost to elbows, valves, filters and the regulator, spread along the line.",
               5.0, "ratio", True, True, 0.0, 50.0, 0.5),
    Assumption("expander_eff", "Expander efficiency (isentropic)",
               "Share of the ideal (isentropic) expansion work the air expander turns into shaft work. "
               "Rough ranges: vane air motors 0.2–0.4, scroll/screw expanders 0.5–0.7, turbines 0.7–0.85.",
               0.60, "percent", True, True, 0.0, 1.0, 0.05),
    Assumption("generator_eff", "Generator efficiency",
               "Shaft power to electrical power at the generator terminals. Small PM alternators 0.8–0.93.",
               0.90, "percent", True, False, 0.0, 1.0, 0.01),
    Assumption("electrical_eff", "Electrical-system efficiency",
               "Rectifier/inverter, controller and wiring losses after the generator. 1.0 = none.",
               0.95, "percent", True, False, 0.0, 1.0, 0.01),
    Assumption("gen_duration", "Generator energy period",
               "How long the energy readout (kWh) runs the generator at today's output: "
               "1 hour, 1 day, 1 week, 30 days or 1 year.",
               86400.0, "hours", True, False, 3600.0, 31536000.0,
               choices=(3600.0, 86400.0, 604800.0, 2592000.0, 31536000.0)),
    # ---- structural ------------------------------------------------------
    Assumption("steady", "Steady state",
               "No start-up, surging, slugging or water hammer. The trompe has settled."),
    Assumption("one_d", "1-D flow",
               "Pressure, velocity and void fraction are averaged over each pipe cross-section."),
    Assumption("isothermal", "Isothermal compression",
               "Air takes the water temperature instantly (tiny bubbles, huge contact area). Air power and "
               "efficiency are the isothermal work at the water temperature, the temperature the air is actually "
               "compressed at. A compressor rated at a different intake temperature differs by the ratio of "
               "absolute temperatures (about 1% per 3 °C)."),
    Assumption("momentum", "No acceleration term",
               "The mixture slows slightly as the bubbles shrink; the pressure this recovers (under 1 kPa) is "
               "ignored. Pipe and gas are otherwise solved by a 1-D momentum balance with a homogeneous mixture."),
    Assumption("friction_model", "Pipe friction",
               "Darcy friction factor: 64/Re below Re = 2300, the Haaland correlation above, with a sharp jump "
               "between them (no transition zone)."),
    Assumption("correlations", "Property formulas",
               "Water density (Kell type), viscosity (Vogel), vapour pressure (Magnus over water; frost point "
               "over ice below 0 °C), atmosphere by altitude (International Standard Atmosphere, plus the "
               "barometer offset). Relative humidity is over water, as weather reports give it."),
    Assumption("intake_direct", "The mixing head is not modelled in detail",
               "Self-inducting: the air drawn comes from the energy balance, not from the intake's suction "
               "hydraulics; the only mixing-head physics is the fixed mixing-head loss."),
    Assumption("vertical", "Straight vertical pipes",
               "Downcomer length = vertical drop from headrace surface to chamber water; riser length = rise from "
               "chamber water to tailrace surface. True only for straight vertical pipes: a sloped or bent pipe "
               "is longer than its drop (more friction, same pressure). No bends."),
    Assumption("submergence", "Pipe-end submergence ignored",
               "Downcomer outlet and riser inlet treated as being at the chamber water level."),
    Assumption("inlet_head", "Inlet velocity head uses water velocity",
               "The pressure drop accelerating the mix at the intake ignores the air's share. With free-fall "
               "the jet lands on the column's surface at atmospheric pressure; the entrance loss and velocity "
               "head are part of the free-fall loss."),
    Assumption("henry", "Henry's law gas solubility",
               "O₂ 1.3×10⁻³, N₂ 6.1×10⁻⁴ and argon 1.4×10⁻³ mol/(L·atm) at 25 °C, van't Hoff corrected for "
               "water temperature. Each gas dissolves toward its partial pressure in the bubble, which is the "
               "pressure less the water vapour. Salinity and other dissolved substances are ignored."),
    Assumption("air_comp", "Air is O₂ + N₂ + argon",
               "20.95 % O₂, 0.93 % argon, the rest N₂ (CO₂ and trace gases lumped in). The intake's water vapour "
               "is not counted as air: it condenses into the water as the bubbles are compressed. Inside the "
               "pipe the bubbles are saturated with vapour at the water temperature, which adds to their volume."),
    Assumption("no_chamber_dissolve", "No dissolving after the downcomer",
               "Gas stops dissolving once it reaches the chamber; the riser carries water only."),
    Assumption("riser_water_only", "Riser density = water",
               "Bubbles carried under into the riser do not lighten the riser column."),
    Assumption("separation_rise", "Chamber separation by rise time",
               "A bubble escapes the water if it can rise to the surface before the water carries it "
               "the length of the chamber (bubbles evenly spread in depth, rising at the speed of their "
               "shrunk size)."),
    Assumption("demand_fixed", "Demand doesn't set the pressure",
               "Chamber pressure is set by the riser column alone. The power target only decides how much air "
               "is used, vented or drawn from storage. The chamber is a simple horizontal cylinder."),
    Assumption("model_limit", "Physical limits are enforced",
               "If the model ever gives over 100% efficiency, a negative airflow, a power budget that doesn't "
               "add up or a non-numeric result, the numbers are capped and MODEL_LIMIT warns."),
    Assumption("free_air", "Free air definition",
               "Free air (cfm) is volume at site atmospheric pressure, intake air temperature and intake humidity. "
               "scfm converts the same dry air to standard conditions."),
    Assumption("humid_out", "Delivered air is saturated",
               "Air leaves the chamber saturated (100% RH) at water temperature and chamber pressure, so its "
               "pressure dew point equals the water temperature whatever the intake humidity was. Expanded "
               "to atmosphere it is much drier."),
    Assumption("line_temp", "Air line surroundings",
               "The air line runs through air at the air temperature (not buried). Air leaves the chamber at "
               "the water temperature and drifts toward the air temperature along the line."),
    Assumption("line_flow", "Air line flow model",
               "Steady compressible flow in a straight pipe of the chosen length and diameter: Darcy friction "
               "(Haaland), fittings spread along it, heat exchange at U. The line's loss does not throttle the "
               "trompe: if it can't carry enough air for the power target, the generator runs at the most "
               "the line can deliver and the rest of the air vents."),
    Assumption("gen_model", "Generator is an ESTIMATE (isentropic expander)",
               "The generator draws the air it needs to make the power target (kW), as far as the trompe "
               "and the air line allow; that air runs an expander and generator. Air is a dry ideal gas "
               "(γ = 1.4, R = 287 J/(kg·K)); the expander gets the isentropic enthalpy drop from the pressure "
               "and temperature at the end of the air line (absolute) down to site atmosphere, times its efficiency, then times the generator and electrical efficiencies. "
               "Airflow is the standard (dry) mass flow, not chamber pressure. Exhaust icing, moisture "
               "and re-heating are not modelled; the exhaust is very cold."),
    Assumption("operating_point", "Operating point",
               "Self-inducting: if the pipes can take the whole supply, all of it flows and the intake draws "
               "the air that balances the riser (free-fall only if the valve or choke limit stops it). If "
               "they can't, the headrace spills and the trompe settles at the water flow that draws the "
               "most air. Fixed ratio: if the pipe could take more water than you supply, the level drops "
               "inside the downcomer (free-fall); if it can't pass all the water with all the air, it "
               "settles wherever it swallows the most air: spilling water (only if the intake still takes "
               "the full air ratio there) or rejecting part of the air."),
]

BY_KEY = {a.key: a for a in ASSUMPTIONS}


def default_params():
    return {a.key: a.value for a in ASSUMPTIONS if a.value is not None}
