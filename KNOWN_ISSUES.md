# Known Issues: TrompeTek (model 0.7)

Ordered roughly by how much each one affects the answers. Sources for the
real-world sites are in `physics/library.py`.

## Model (physics)

1. *(Fixed in model 0.7, see below.)* The air intake was an input, but real trompes self-induct.

2. *(Fixed in model 0.7, see below.)* No loss at the mixing head.

3. **Validated against four real plants, loosely.** The Trompe Library (OTHER section) compares the
   model with each site's record (`tests/test_library.py`). With default assumptions:

   | Site | Record | Model |
   |---|---|---|
   | Ainsworth (water and air on record) | 4,667 scfm, 70 % | 4,469 scfm, 69 % before dissolving (66 % after) |
   | Ragged Chutes (water estimated from its reported 82 %) | 40,000 cfm | 41,182 scfm |
   | Magog | 60 % | 75 % before dissolving (72 % after) |
   | Dynamic Earth | ~150 scfm, ~57 % at 0.40 m³/s | 193 scfm, 54 % |

   Open gaps:
   - **Magog is 15 points high.** It was Taylor's first plant; later ones were reported as about
     20 % better, so its mixing head probably lost far more than 0.9 m. Sites can't carry their own
     assumptions yet.
   - **Dynamic Earth's air is high but its efficiency is close.** The two records can't both hold at a
     5 m head: the pumps gave 2.2–5 m depending on flow. Per-test heads (Sivret 2018, Millar & Young
     2024) are still needed.
   - **Most inputs are estimates** (riser and chamber sizes for every historic site; Magog's flow
     comes from a table with inferred units). The records are second-hand.
   - Ragged Chutes only checks consistency, because its water flow was derived from its reported
     efficiency.

4. **Dissolution rate is calibrated to one expectation.**
   k_L = 0.1 mm/s (was 0.4) makes Dynamic Earth lose about 1.7 % of its air, close to Millar's
   expected 1.5 %. The historic sites then lose 3–9 %, at the low end of the 3–27 % their yields
   suggest, and the default trompe loses 11 %. A single k_L can't fit both ends if the literature's
   "about 20 points" efficiency correction is right.
   *Fix:* make k_L depend on bubble size and slip, and calibrate on measured yields.

5. **Low-oxygen air is computed but never flagged.**
   We compute O₂ (about 18.2% at the default), and real mines had trouble keeping
   lamps lit at 17.6–17.7%.
   *Fix:* add a LOW_OXYGEN mode (WARN below 19.5%, OSHA's oxygen-deficient
   level).

6. **The riser is water only.**
   We ignore gas coming back out of solution as the water rises (the "milky"
   tailrace at Ragged Chutes), which could give an air-lift that recovers some
   loss. Carry-under bubbles also don't lighten the riser column, which would
   lower the chamber pressure.

7. **One bubble size, no coalescence.**
   The 55% void-fraction choke limit (fitted to Ainsworth) stands in for slug flow. In reality small
   bubbles are the ones carried under, and the inlet "gobbling" comes from
   coalescence. A bubble-size distribution would capture both.

8. **Cavitation doesn't limit flow.**
   At extreme speeds the intake pressure would go below a perfect vacuum. We flag
   it but keep solving, so the numbers past that point are unreliable.

9. **The operating point rule is a guess.**
   When the supply can't pass with all the air, we choose spill or reject
   (whichever swallows more air). Real behaviour depends on the intake hydraulics.
   Since model 0.7 it only applies when the headrace spills (self-inducting) or in fixed-ratio mode.

10. **Smaller simplifications** (all listed in-game under `A`):
    - a jump in the friction factor at Re = 2300;
    - intake velocity head uses water velocity only (Dynamic Earth measured about
      −2,000 Pa at the inductor, so the bubbles expand);
    - no dissolution in the chamber;
    - simple Henry's law with no salinity or co-solutes;
    - free air at intake temperature and humidity; intake vapour is not counted as air
      (it condenses into the water); bubbles in the pipe are saturated with vapour at the water
      temperature;
    - no swarm (crowding) effect on bubble rise speed; no acceleration term in the momentum balance;
    - steady state only: no surging, start-up, or level control;
    - the chamber is a simple horizontal cylinder; the air store only gives a
      drain time;
    - demand doesn't change the pressure;
    - open loop only: no closed-loop pumps or heat build-up.

## Game / UI

11. **Not checked in a real window.** Visuals were checked through an SVG export,
    because screen capture wasn't permitted. Things to check by eye: text overlaps,
    gauge placement, and the menu clicks.
12. **Fixed window size** of about 1300 × 850. It may not fit a small laptop screen
    and can't be resized.
13. **(Resolved) Status banner cut off in SVG exports.** The running state moved off
    the drawing to the board at the top of the right panel.
14. **Particle performance not measured.** Up to 400 bubbles and 600 particles
    redraw at 30 fps on the Tk canvas.
15. **The app is unsigned** and has had no security review (see SECURITY.md). The first
    launch needs System Settings → Privacy & Security → Open Anyway.
16. **Failure animations are first drafts.** One `_fx_*` function per mode, registered
    in `FAILURE_FX` in `ui/scene.py`, ready to customise. `NO_AIR`, `NO_PRESSURE` and
    `LOW_EFFICIENCY` have no dedicated animation yet.

17. *(Fixed in model 0.5, see below.)* The energy budget's leftover "slip & mixing" term used
    to go negative at tiny falls.

## Fixed in model 0.7 (validation against the Trompe Library)

The library sites showed the model far below their records (Ainsworth 33 % against 70 %), with most
of the water power lost as free-fall. Causes and fixes:
- **Self-inducting intake (old #1).** The air intake is now a limit (a valve, default 100 %), and the
  trompe draws whatever air balances the column against the riser. Spare head only becomes free-fall
  when the limit or the choke stops it drawing more, and FREE_FALL now says which. The old behaviour
  is still there: ADVANCED → Self-inducting intake OFF. When the headrace spills, the trompe settles
  at the water flow that draws the most air. A trompe whose fall can't pay the mixing-head loss is
  AIR_BOUND. The default trompe no longer shows a Falling Jet: 0.76 air per water, 77 % efficient.
- **Choke limit 0.40 → 0.55.** At 0.40 no historical plant could be reproduced. 0.55 is fitted to
  Ainsworth, the only site with both water and air on record.
- **Mixing-head loss (old #2).** A new ADVANCED assumption, 0.9 m by default (measured at Dynamic
  Earth), whenever air is drawn. It is modelled as a short free-fall below the head, so the column
  starts at atmospheric pressure. It shows as "mixing head" in the power bar, with a new DETRAINMENT
  warning when it eats over 10 % of the fall.
- **k_L 0.4 → 0.1 mm/s** (see #4).
- **Efficiency before dissolving** (`efficiency_gross`) is reported next to the delivered figure,
  because historical tests counted air before any dissolved.
- Default results: 82.6 psig, 39.7 cfm (40.8 scfm), 76.6 % (85.9 % before dissolving), 10.9 % dissolved.

## Fixed in the model 0.5 audit

- **Over 100 % efficiency and negative airflow from ADVANCED settings.** With C0 = 1.5 and a
  0.66 choke limit the default trompe showed 134 % efficiency; at a 0.70 limit, negative airflow.
  Two causes: the choke cap divided by (1 − α_max·C0), which is zero or negative once
  α_max ≥ 1/C0; and at high void the drift-flux model let bubbles move down faster than the
  water, which creates energy in a 1-D model. Fixes: bubbles never outrun the water
  (u_b = min(C0·j − v, j)); the choke cap also has a no-slip limit and no longer divides by
  zero. A test sweeps the ADVANCED settings; the worst case is now 91 % (a no-slip ideal).
  As a safety net, any result over 100 %, negative, non-numeric, or with the power budget more than
  5 % short is capped and flagged MODEL_LIMIT.
- **Negative "slip & mixing" power (old #17).** The cause was the accounting, not the momentum
  balance: dissolved air was charged the full compression work, but most of it dissolves before
  reaching full pressure. It is now charged only up to the depth where it dissolved. The leftover
  no longer goes negative anywhere in the test sweeps (was −7.7 % at a 5 ft fall).
- **Bubble rise speed ignored bubble size.** Bubbles shrink to about half their diameter at depth
  and rise slower. The rise speed now scales with rigid-sphere drag (Haider & Levenspiel), never
  above `v_gj`, in the pipe and in the chamber's separation check.
- **Chamber fill meant two things.** It was an area share for flow and storage but a depth share
  for bubble rise. It is now an area share throughout, and the depth comes from the circular segment.
- **Dissolving rate was too low by a factor (1 − void).** The interfacial area is per mixture volume,
  so the water's concentration changes by k_L·a·dz/j_w, not k_L·a·dz/u_w.
- **Smaller fixes:** argon is tracked as its own gas (2.4 times as soluble as N₂); gas dissolves
  toward its partial pressure (pressure less water vapour), and inflow saturation uses the dry-air
  pressure; vapour adds to bubble volume; the dew point at 1 atm becomes a frost point below 0 °C;
  with free-fall the column starts at atmospheric pressure (the entrance loss is part of the fall);
  the cavitation check looks at the lowest pressure anywhere in the downcomer, not just the intake;
  the operating point no longer picks a choked "full air" trickle when the intake rejects air anyway.
- Default results moved a little: 82.6 psig, 28.9 cfm (29.7 scfm), 55.8 %, 18 % dissolved, O₂ 18.2 %,
  free-fall 14.3 ft, which is now over the 5 % FREE_FALL threshold.

## Fixed in the v0.2 audit

- **Integration error in the downcomer march (was up to ~10 % of gauge pressure).**
  The first-order Euler step gave answers that depended on the slice count. Heun
  (2nd-order) integration brought the error under 0.1 %, and a resolution test
  now guards it.
- **A failure dialog could crash on redraw** once its queue was empty. It now
  closes itself, and the self-test covers it.

## New failure-mode candidates from the research
Added to `NOT_YET_MODELLED` in `physics/failures.py`:
- LOW_OXYGEN_AIR
- DETRAINMENT_ZONE (now modelled: DETRAINMENT, model 0.7)
- RISER_AIRLIFT
- SEPARATOR_FROTH
- PUMP_SUCTION_VORTEX
- CLOSED_LOOP_HEAT
- DEMAND_CENTRE_CLOSED
- INTAKE_PIPE_REPAIR
