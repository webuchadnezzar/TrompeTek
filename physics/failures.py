"""Catalog of every way a trompe can fail or misbehave.

Each mode has an `animation` field describing what the scene shows. It is the
hook for customising each animation later. Run `python -m physics --failures`
to print this catalog as Markdown (that is how FAILURES.md is generated).
"""
import re
from dataclasses import dataclass

FAIL, WARN, INFO = "FAIL", "WARN", "INFO"
SEVERITY_RANK = {FAIL: 3, WARN: 2, INFO: 1}


@dataclass(frozen=True)
class FailureMode:
    id: str
    severity: str
    title: str
    cause: str
    effect: str
    fix: str
    animation: str


CATALOG_LIST = [
    FailureMode(
        "NO_HEAD", FAIL, "Dead Pond",
        "The tailrace is level with or above the headrace, or pipe losses eat all the fall.",
        "No water flows. No air is made.",
        "Lower the tailrace or raise the headrace so the water has a fall to work with.",
        "Water turns grey-blue and still. No bubbles. Gauge needle at zero."),
    FailureMode(
        "BUBBLE_STALL", FAIL, "Bubbles Stall",
        "Water in the downcomer moves down slower than bubbles rise. The pipe is too wide for the flow.",
        "Air can't be carried down. It burps back out of the intake.",
        "Use a narrower downcomer or more water.",
        "Bubbles rise up the downcomer and pop at the intake. Nothing reaches the chamber."),
    FailureMode(
        "AIR_BOUND", FAIL, "Air-Bound Column",
        "Too much air makes the downcomer column lighter than the riser column it has to push against.",
        "The trompe can't swallow any air. Water flows, but no air is made.",
        "Reduce the air intake, deepen the fall (raise the headrace) or lower the tailrace.",
        "Big burps at the intake. The downcomer holds only water. The air line is dead."),
    FailureMode(
        "AIR_REJECTED", WARN, "Air Rejected",
        "Fixed-ratio intake only: the column can't carry all the air you feed it against the back-pressure.",
        "Only part of the air is swallowed. The rest burps back out of the intake.",
        "Reduce the air intake, or add fall.",
        "Some bubbles bounce back up and out of the intake, in proportion to the rejected share."),
    FailureMode(
        "INLET_CHOKE", WARN, "Intake Choking",
        "The intake would take more air than the choke limit (void fraction at the intake) allows.",
        "Bubbles would merge into slugs. The excess air blows back, and any head it would have used is wasted.",
        "Speed the water up (narrower downcomer or more water), or lower the air-intake limit.",
        "Burping bubbles at the intake. The upper downcomer is crowded."),
    FailureMode(
        "FREE_FALL", WARN, "Falling Jet",
        "The downcomer could carry more water than you supply and the intake can't draw more air to use "
        "the head (its limit or the choke stops it), so the level inside the pipe drops.",
        "Water free-falls inside the pipe before the bubbly column starts. That fall is wasted head.",
        "Raise the air-intake limit, narrow the downcomer, add water, or raise the tailrace for more pressure.",
        "An empty upper downcomer with a thin falling jet, and splashes where it hits the column."),
    FailureMode(
        "DETRAINMENT", WARN, "Mixing-Head Loss",
        "The head lost below the mixing head (bubbles merge, the water falls through a void, air is "
        "drawn back in) is more than 10% of the fall.",
        "That head never compresses any air. Small falls suffer most.",
        "Use a deeper fall, or a better mixing head (lower the Mixing-head loss in ADVANCED, e.g. an in-line mixer).",
        "A short void and splash just below the intake."),
    FailureMode(
        "SPILLWAY", INFO, "Spillway Overflow",
        "You supply more water than the pipes can carry at this setting.",
        "The extra water spills over the headrace and goes back down the river unused.",
        "Widen the downcomer or riser to use more of the water.",
        "Extra water pours over the headrace and runs down the river bypass."),
    FailureMode(
        "HIGH_FRICTION", WARN, "Pipes Too Narrow",
        "Pipe friction eats more than 30% of the water's power.",
        "Less air, or less water through the pipes.",
        "Widen the downcomer and/or the riser.",
        "Pipe walls glow amber. The flow looks strained."),
    FailureMode(
        "CAVITATION", WARN, "Suction at Intake",
        "Water enters so fast that intake pressure falls below about 1/3 atm.",
        "Bubbles balloon, the column becomes unstable, and vapour can form.",
        "Widen the downcomer or use a smoother entrance (lower the entrance loss).",
        "The intake flickers. Bubbles at the top are drawn oversized."),
    FailureMode(
        "CARRY_UNDER", WARN, "Carry-Under",
        "The chamber is too small or short. Water sweeps bubbles into the riser before they can rise out.",
        "Air escapes up the riser and is lost at the tailrace.",
        "Make the chamber longer or larger.",
        "Bubbles travel up the riser and pop at the tailrace."),
    FailureMode(
        "FIZZY_TAILRACE", WARN, "Fizzy Tailrace",
        "More than 20% of the air dissolves into the water under pressure.",
        "That air leaves with the tailwater and fizzes out at the surface.",
        "Use colder water, bigger bubbles, faster flow (less contact time) or lower pressure.",
        "Lots of fizz dots rise from the tailrace pool."),
    FailureMode(
        "AIR_STARVED", WARN, "Air Starved",
        "The power target needs more air than the trompe makes.",
        "The generator makes less than the target. Stored air drains; the chamber water level rises and "
        "eventually floods the air line.",
        "Lower the power target, or make more air (more water, more air intake, more pressure).",
        "The air pocket flashes red and the air line sputters."),
    FailureMode(
        "BLOW_OFF", INFO, "Blow-Off",
        "The trompe makes more air than is being used.",
        "The excess vents through the blow-off pipe. Pressure is still held.",
        "Raise the power target, or accept the vented air.",
        "A geyser sprays from the blow-off pipe in proportion to the vented air."),
    FailureMode(
        "NO_AIR", INFO, "No Air Intake",
        "The air intake is set to zero.",
        "Water flows but nothing is compressed.",
        "Raise the air intake.",
        "Clear water in the downcomer. No bubbles."),
    FailureMode(
        "NO_PRESSURE", INFO, "Barely Compressed",
        "The tailrace is nearly level with the chamber, so there is almost no back-pressure column.",
        "Air comes out at almost atmospheric pressure.",
        "Raise the tailrace (deepen the chamber below it).",
        "The gauge barely moves."),
    FailureMode(
        "ICE", WARN, "Ice Risk",
        "Water at or near freezing.",
        "Ice at the intake and in shallow pipes. Real trompes stopped in hard winters.",
        "Draw water from deeper or protect the intake.",
        "Ice crystals form around the headrace."),
    FailureMode(
        "WARM_WATER", INFO, "Warm Water",
        "Water above 25 °C.",
        "Less gas dissolves (good), but the air is more humid and the water is slightly lighter.",
        "None needed. Note the higher dew point.",
        "Faint steam above the ponds."),
    FailureMode(
        "LINE_CONDENSATE", WARN, "Condensate in the Air Line",
        "The air leaves the chamber saturated at the water temperature. The air line outside is colder, "
        "so it cools below the air's pressure dew point.",
        "Liquid water collects in the line and tools. Below freezing it forms ice plugs.",
        "Bury or insulate the line, fit a drain trap and receiver at the low point, or reheat the air.",
        "Drips fall from the air line."),
    FailureMode(
        "LOW_EFFICIENCY", INFO, "Low Efficiency",
        "Less than 25% of the water's power ends up as compressed air.",
        "It works, but wastefully.",
        "See the power bar for where the energy goes.",
        "The power bar is mostly not green."),
    FailureMode(
        "MODEL_LIMIT", WARN, "Model Out of Bounds",
        "The model's answer broke a physical limit: more compressed-air power than the water supplies "
        "(over 100% efficiency), a negative airflow, a power budget that doesn't add up, or a non-numeric "
        "result. This comes from extreme ADVANCED settings, not from a real trompe.",
        "The numbers are capped at the limit (efficiency at 100%, airflow at zero) and should not be trusted.",
        "Bring the ADVANCED settings (drift-flux coefficient, choke limit, bubble size) back toward their "
        "defaults, or press R to reset.",
        "None: shown in the log."),
    FailureMode(
        "DRY_RIVER", WARN, "River Reach Dewatered",
        "So much of the river is diverted (and used) that little is left between the intake and the tailrace.",
        "The bypassed stretch of river runs thin or dry: harm to fish and plants, and usually against "
        "the terms of a water permit. The trompe itself works fine.",
        "Divert less, or design for a bigger river. Water the trompe can't use spills back and counts.",
        "The river between the intake and the tailrace thins to a dry, dotted bed."),
]

CATALOG_LIST += [
    FailureMode(
        "AIR_LINE_LOSS", WARN, "Air Line Pressure Loss",
        "The air line is long, narrow or full of fittings, so friction eats more than 10% of the pressure "
        "before the air reaches the generator.",
        "The generator gets lower pressure and makes less power.",
        "Use a wider or shorter air line, or fewer fittings.",
        "The air line turns orange."),
    FailureMode(
        "AIR_LINE_CHOKED", WARN, "Air Line Too Small",
        "The air line can't carry enough air for the power target: past a point, more air just loses more "
        "pressure in the line (or nears the speed of sound) and the generator makes less, not more.",
        "The generator runs at the most power the line can deliver, short of the target.",
        "Use a wider or shorter air line, or lower the power target.",
        "The air line turns red."),
    FailureMode(
        "EXPANDER_FROST", WARN, "Expander Frosting",
        "Expanding air gets very cold. The exhaust is below freezing and below the air's dew point, so its "
        "moisture freezes in the expander.",
        "Frost builds up in the expander and exhaust. Real machines lose power and can jam.",
        "Lower the pressure ratio, warm the air before the expander (a longer line on a warm day), "
        "or use drier air.",
        "Frost flakes puff out of the generator's exhaust."),
]
CATALOG = {m.id: m for m in CATALOG_LIST}

# Failure ideas noticed but not yet modelled (candidates for future modes).
NOT_YET_MODELLED = [
    # --- from research on real installations (see RESEARCH_REAL_EXAMPLES.md) ---
    ("LOW_OXYGEN_AIR", "O₂ dissolves faster than N₂, so delivered air was ~17.6–17.7 % O₂ at real mines "
                       "(Victoria Mine, MI); lamps and candles burned poorly. The model already computes O₂."),
    ("RISER_AIRLIFT", "Dissolved gas comes back out as the water rises (the 'milky' tailrace at Ragged "
                      "Chutes), possibly returning some lost work."),
    ("SEPARATOR_FROTH", "Froth and surface motion corrupt the separator level reading, the only control "
                        "signal (Dynamic Earth uses a stilling well)."),
    ("PUMP_SUCTION_VORTEX", "Closed-loop HACs: vortices at the pump suctions in the tailrace tank."),
    ("CLOSED_LOOP_HEAT", "Closed-loop HACs: compression heat builds up in the recirculated water and has to "
                         "be removed (fans); warmer water dissolves less gas."),
    ("DEMAND_CENTRE_CLOSED", "The most common historical 'failure': the mine it served shut down "
                             "(Ainsworth after 13 years, Victoria after 16, Ragged Chutes after 72)."),
    ("INTAKE_PIPE_REPAIR", "Rare major maintenance: Ragged Chutes closed in 1961 to repair its air intake pipe."),
    # --- pipe ratings (see PRESETS.md §7) ---
    ("PIPE_BURST", "Pressure across the wall exceeds burst (or rating × safety factor); usually at the "
                   "bottom of the riser/downcomer, or anywhere in a dry shaft."),
    ("PIPE_OVER_RATING", "Above the temperature-derated working pressure but below burst."),
    ("PIPE_COLLAPSE", "Pressure squeezing inward exceeds the collapse limit: a flooded shaft squeezes the "
                      "lighter bubbly downcomer, or suction at the intake."),
    ("LOW_SURGE_MARGIN", "Steady pressure is fine, but a water-hammer spike (Joukowsky) would exceed the rating."),
    ("OVER_TEMPERATURE", "Water above the pipe material's maximum service temperature."),
    # --- earlier ideas ---
    ("CAVITATION_CHOKING", "Vapour forming at the intake should cap the flow; the model only flags it "
                           "and keeps going (the numbers become unreliable)."),
    ("INLET_VORTEX", "An air-core vortex forms at the intake and gulps uncontrolled air."),
    ("SLUG_FLOW", "Large Taylor bubbles form and rise against the flow (currently stood in for by the choke limit)."),
    ("SURGE", "The headrace level oscillates and the flow pulses (needs a time-dependent model)."),
    ("WATER_HAMMER", "Sudden demand changes slam the water columns."),
    ("AIR_LINE_FLOODING", "A starved chamber floods and sends water down the air line."),
    ("ROCK_LEAKAGE", "Compressed air leaks out through fractured rock around the chamber (a real problem in rock-cut chambers)."),
    ("DEBRIS_CLOG", "Leaves, ice or sediment block the intake or air tubes."),
    ("RISER_SIPHON_BREAK", "Air enters the riser crest and breaks the flow."),
    ("BLOWOFF_GEYSER_INSTABILITY", "The blow-off pipe surges violently instead of venting smoothly."),
    ("SUPERSATURATED_TAILRACE", "Dissolved-gas supersaturation harms fish downstream (gas bubble disease)."),
]


def to_markdown():
    lines = ["# Trompe Failure Modes", "",
             "Generated from `physics/failures.py` (`python -m physics --failures`).",
             "Severity: **FAIL** = no compressed air, **WARN** = works badly, **INFO** = a state worth knowing.",
             ""]
    for m in CATALOG_LIST:
        lines += [f"## {m.id}: {m.title} ({m.severity})", "",
                  f"- **Cause:** {m.cause}",
                  f"- **Effect:** {m.effect}",
                  f"- **Fix:** {m.fix}",
                  f"- **Animation:** {m.animation}", ""]
    lines += ["## Not yet modelled", ""]
    lines += [f"- **{k}**: {v}" for k, v in NOT_YET_MODELLED]
    return "\n".join(lines) + "\n"


# Detail strings carry unit-tagged numbers like ⟨velocity|1.23⟩ so the UI can
# render them in whichever unit system is active.
_TOKEN = re.compile(r"⟨(\w+)\|([-0-9.e+]+)⟩")


def q(kind, value):
    return f"⟨{kind}|{value!r}⟩"


def render(text, system):
    from . import units as U
    return _TOKEN.sub(lambda m: U.fmt(m.group(1), float(m.group(2)), system), text)
