# Trompe Failure Modes

Generated from `physics/failures.py` (`python -m physics --failures`).
Severity: **FAIL** = no compressed air, **WARN** = works badly, **INFO** = a state worth knowing.

## NO_HEAD: Dead Pond (FAIL)

- **Cause:** The tailrace is level with or above the headrace, or pipe losses eat all the fall.
- **Effect:** No water flows. No air is made.
- **Fix:** Lower the tailrace or raise the headrace so the water has a fall to work with.
- **Animation:** Water turns grey-blue and still. No bubbles. Gauge needle at zero.

## BUBBLE_STALL: Bubbles Stall (FAIL)

- **Cause:** Water in the downcomer moves down slower than bubbles rise. The pipe is too wide for the flow.
- **Effect:** Air can't be carried down. It burps back out of the intake.
- **Fix:** Use a narrower downcomer or more water.
- **Animation:** Bubbles rise up the downcomer and pop at the intake. Nothing reaches the chamber.

## AIR_BOUND: Air-Bound Column (FAIL)

- **Cause:** Too much air makes the downcomer column lighter than the riser column it has to push against.
- **Effect:** The trompe can't swallow any air. Water flows, but no air is made.
- **Fix:** Reduce the air intake, deepen the fall (raise the headrace) or lower the tailrace.
- **Animation:** Big burps at the intake. The downcomer holds only water. The air line is dead.

## AIR_REJECTED: Air Rejected (WARN)

- **Cause:** Fixed-ratio intake only: the column can't carry all the air you feed it against the back-pressure.
- **Effect:** Only part of the air is swallowed. The rest burps back out of the intake.
- **Fix:** Reduce the air intake, or add fall.
- **Animation:** Some bubbles bounce back up and out of the intake, in proportion to the rejected share.

## INLET_CHOKE: Intake Choking (WARN)

- **Cause:** The intake would take more air than the choke limit (void fraction at the intake) allows.
- **Effect:** Bubbles would merge into slugs. The excess air blows back, and any head it would have used is wasted.
- **Fix:** Speed the water up (narrower downcomer or more water), or lower the air-intake limit.
- **Animation:** Burping bubbles at the intake. The upper downcomer is crowded.

## FREE_FALL: Falling Jet (WARN)

- **Cause:** The downcomer could carry more water than you supply and the intake can't draw more air to use the head (its limit or the choke stops it), so the level inside the pipe drops.
- **Effect:** Water free-falls inside the pipe before the bubbly column starts. That fall is wasted head.
- **Fix:** Raise the air-intake limit, narrow the downcomer, add water, or raise the tailrace for more pressure.
- **Animation:** An empty upper downcomer with a thin falling jet, and splashes where it hits the column.

## DETRAINMENT: Mixing-Head Loss (WARN)

- **Cause:** The head lost below the mixing head (bubbles merge, the water falls through a void, air is drawn back in) is more than 10% of the fall.
- **Effect:** That head never compresses any air. Small falls suffer most.
- **Fix:** Use a deeper fall, or a better mixing head (lower the Mixing-head loss in ADVANCED, e.g. an in-line mixer).
- **Animation:** A short void and splash just below the intake.

## SPILLWAY: Spillway Overflow (INFO)

- **Cause:** You supply more water than the pipes can carry at this setting.
- **Effect:** The extra water spills over the headrace and goes back down the river unused.
- **Fix:** Widen the downcomer or riser to use more of the water.
- **Animation:** Extra water pours over the headrace and runs down the river bypass.

## HIGH_FRICTION: Pipes Too Narrow (WARN)

- **Cause:** Pipe friction eats more than 30% of the water's power.
- **Effect:** Less air, or less water through the pipes.
- **Fix:** Widen the downcomer and/or the riser.
- **Animation:** Pipe walls glow amber. The flow looks strained.

## CAVITATION: Suction at Intake (WARN)

- **Cause:** Water enters so fast that intake pressure falls below about 1/3 atm.
- **Effect:** Bubbles balloon, the column becomes unstable, and vapour can form.
- **Fix:** Widen the downcomer or use a smoother entrance (lower the entrance loss).
- **Animation:** The intake flickers. Bubbles at the top are drawn oversized.

## CARRY_UNDER: Carry-Under (WARN)

- **Cause:** The chamber is too small or short. Water sweeps bubbles into the riser before they can rise out.
- **Effect:** Air escapes up the riser and is lost at the tailrace.
- **Fix:** Make the chamber longer or larger.
- **Animation:** Bubbles travel up the riser and pop at the tailrace.

## FIZZY_TAILRACE: Fizzy Tailrace (WARN)

- **Cause:** More than 20% of the air dissolves into the water under pressure.
- **Effect:** That air leaves with the tailwater and fizzes out at the surface.
- **Fix:** Use colder water, bigger bubbles, faster flow (less contact time) or lower pressure.
- **Animation:** Lots of fizz dots rise from the tailrace pool.

## AIR_STARVED: Air Starved (WARN)

- **Cause:** The power target needs more air than the trompe makes.
- **Effect:** The generator makes less than the target. Stored air drains; the chamber water level rises and eventually floods the air line.
- **Fix:** Lower the power target, or make more air (more water, more air intake, more pressure).
- **Animation:** The air pocket flashes red and the air line sputters.

## BLOW_OFF: Blow-Off (INFO)

- **Cause:** The trompe makes more air than is being used.
- **Effect:** The excess vents through the blow-off pipe. Pressure is still held.
- **Fix:** Raise the power target, or accept the vented air.
- **Animation:** A geyser sprays from the blow-off pipe in proportion to the vented air.

## NO_AIR: No Air Intake (INFO)

- **Cause:** The air intake is set to zero.
- **Effect:** Water flows but nothing is compressed.
- **Fix:** Raise the air intake.
- **Animation:** Clear water in the downcomer. No bubbles.

## NO_PRESSURE: Barely Compressed (INFO)

- **Cause:** The tailrace is nearly level with the chamber, so there is almost no back-pressure column.
- **Effect:** Air comes out at almost atmospheric pressure.
- **Fix:** Raise the tailrace (deepen the chamber below it).
- **Animation:** The gauge barely moves.

## ICE: Ice Risk (WARN)

- **Cause:** Water at or near freezing.
- **Effect:** Ice at the intake and in shallow pipes. Real trompes stopped in hard winters.
- **Fix:** Draw water from deeper or protect the intake.
- **Animation:** Ice crystals form around the headrace.

## WARM_WATER: Warm Water (INFO)

- **Cause:** Water above 25 °C.
- **Effect:** Less gas dissolves (good), but the air is more humid and the water is slightly lighter.
- **Fix:** None needed. Note the higher dew point.
- **Animation:** Faint steam above the ponds.

## LINE_CONDENSATE: Condensate in the Air Line (WARN)

- **Cause:** The air leaves the chamber saturated at the water temperature. The air line outside is colder, so it cools below the air's pressure dew point.
- **Effect:** Liquid water collects in the line and tools. Below freezing it forms ice plugs.
- **Fix:** Bury or insulate the line, fit a drain trap and receiver at the low point, or reheat the air.
- **Animation:** Drips fall from the air line.

## LOW_EFFICIENCY: Low Efficiency (INFO)

- **Cause:** Less than 25% of the water's power ends up as compressed air.
- **Effect:** It works, but wastefully.
- **Fix:** See the power bar for where the energy goes.
- **Animation:** The power bar is mostly not green.

## MODEL_LIMIT: Model Out of Bounds (WARN)

- **Cause:** The model's answer broke a physical limit: more compressed-air power than the water supplies (over 100% efficiency), a negative airflow, a power budget that doesn't add up, or a non-numeric result. This comes from extreme ADVANCED settings, not from a real trompe.
- **Effect:** The numbers are capped at the limit (efficiency at 100%, airflow at zero) and should not be trusted.
- **Fix:** Bring the ADVANCED settings (drift-flux coefficient, choke limit, bubble size) back toward their defaults, or press R to reset.
- **Animation:** None: shown in the log.

## DRY_RIVER: River Reach Dewatered (WARN)

- **Cause:** So much of the river is diverted (and used) that little is left between the intake and the tailrace.
- **Effect:** The bypassed stretch of river runs thin or dry: harm to fish and plants, and usually against the terms of a water permit. The trompe itself works fine.
- **Fix:** Divert less, or design for a bigger river. Water the trompe can't use spills back and counts.
- **Animation:** The river between the intake and the tailrace thins to a dry, dotted bed.

## AIR_LINE_LOSS: Air Line Pressure Loss (WARN)

- **Cause:** The air line is long, narrow or full of fittings, so friction eats more than 10% of the pressure before the air reaches the generator.
- **Effect:** The generator gets lower pressure and makes less power.
- **Fix:** Use a wider or shorter air line, or fewer fittings.
- **Animation:** The air line turns orange.

## AIR_LINE_CHOKED: Air Line Too Small (WARN)

- **Cause:** The air line can't carry enough air for the power target: past a point, more air just loses more pressure in the line (or nears the speed of sound) and the generator makes less, not more.
- **Effect:** The generator runs at the most power the line can deliver, short of the target.
- **Fix:** Use a wider or shorter air line, or lower the power target.
- **Animation:** The air line turns red.

## EXPANDER_FROST: Expander Frosting (WARN)

- **Cause:** Expanding air gets very cold. The exhaust is below freezing and below the air's dew point, so its moisture freezes in the expander.
- **Effect:** Frost builds up in the expander and exhaust. Real machines lose power and can jam.
- **Fix:** Lower the pressure ratio, warm the air before the expander (a longer line on a warm day), or use drier air.
- **Animation:** Frost flakes puff out of the generator's exhaust.

## Not yet modelled

- **LOW_OXYGEN_AIR**: O₂ dissolves faster than N₂, so delivered air was ~17.6–17.7 % O₂ at real mines (Victoria Mine, MI); lamps and candles burned poorly. The model already computes O₂.
- **RISER_AIRLIFT**: Dissolved gas comes back out as the water rises (the 'milky' tailrace at Ragged Chutes), possibly returning some lost work.
- **SEPARATOR_FROTH**: Froth and surface motion corrupt the separator level reading, the only control signal (Dynamic Earth uses a stilling well).
- **PUMP_SUCTION_VORTEX**: Closed-loop HACs: vortices at the pump suctions in the tailrace tank.
- **CLOSED_LOOP_HEAT**: Closed-loop HACs: compression heat builds up in the recirculated water and has to be removed (fans); warmer water dissolves less gas.
- **DEMAND_CENTRE_CLOSED**: The most common historical 'failure': the mine it served shut down (Ainsworth after 13 years, Victoria after 16, Ragged Chutes after 72).
- **INTAKE_PIPE_REPAIR**: Rare major maintenance: Ragged Chutes closed in 1961 to repair its air intake pipe.
- **PIPE_BURST**: Pressure across the wall exceeds burst (or rating × safety factor); usually at the bottom of the riser/downcomer, or anywhere in a dry shaft.
- **PIPE_OVER_RATING**: Above the temperature-derated working pressure but below burst.
- **PIPE_COLLAPSE**: Pressure squeezing inward exceeds the collapse limit: a flooded shaft squeezes the lighter bubbly downcomer, or suction at the intake.
- **LOW_SURGE_MARGIN**: Steady pressure is fine, but a water-hammer spike (Joukowsky) would exceed the rating.
- **OVER_TEMPERATURE**: Water above the pipe material's maximum service temperature.
- **CAVITATION_CHOKING**: Vapour forming at the intake should cap the flow; the model only flags it and keeps going (the numbers become unreliable).
- **INLET_VORTEX**: An air-core vortex forms at the intake and gulps uncontrolled air.
- **SLUG_FLOW**: Large Taylor bubbles form and rise against the flow (currently stood in for by the choke limit).
- **SURGE**: The headrace level oscillates and the flow pulses (needs a time-dependent model).
- **WATER_HAMMER**: Sudden demand changes slam the water columns.
- **AIR_LINE_FLOODING**: A starved chamber floods and sends water down the air line.
- **ROCK_LEAKAGE**: Compressed air leaks out through fractured rock around the chamber (a real problem in rock-cut chambers).
- **DEBRIS_CLOG**: Leaves, ice or sediment block the intake or air tubes.
- **RISER_SIPHON_BREAK**: Air enters the riser crest and breaks the flow.
- **BLOWOFF_GEYSER_INSTABILITY**: The blow-off pipe surges violently instead of venting smoothly.
- **SUPERSATURATED_TAILRACE**: Dissolved-gas supersaturation harms fish downstream (gas bubble disease).
