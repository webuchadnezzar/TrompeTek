"""Trompe Library: real hydraulic air compressors (HACs) as loadable designs.

Each site gives a value for every input (SI, like Inputs). `documented` lists the inputs taken
from a record (sometimes converted, e.g. a delivery pressure turned into a riser column); every
other input is an ESTIMATE made to fit the documented numbers, with
the reasoning in `notes`. Sources are in `sources`.

Model geometry, so the conversions below make sense:
  head_height = headrace surface down to the chamber water surface (fall + depth below tailrace)
  tail_height = tailrace surface down to the chamber water surface ≈ delivery pressure as water column

None of these plants drove a generator: they fed drills, mills and mine ventilation. Their power
target is set so the generator uses roughly the air the model delivers, and their air line is the
real air main where one is known.
"""
from dataclasses import dataclass, field

from .model import Inputs, SPEC
from .units import FT, IN, PSI, CFM

G, RHO = 9.81, 1000.0
OPEN = 2.0                       # air-intake limit wide open: the trompe draws its own air
_OPEN_NOTE = "valve wide open: a real trompe draws its own air"
_COLUMN = PSI / (RHO * G)        # m of water per psi


def column(psi_g):
    """Water column (m) that holds air at psi_g gauge."""
    return psi_g * _COLUMN


@dataclass(frozen=True)
class Site:
    key: str
    name: str
    place: str
    years: str
    summary: str                       # one line: what it was and what it did
    record: tuple                      # documented performance, shown for comparison with the model
    inputs: dict                       # SI values for every Inputs field
    documented: tuple                  # input keys taken from a record
    notes: dict = field(default_factory=dict)       # input key -> where the value came from
    sources: tuple = ()
    # performance on record, SI, compared with the model in the library (None = not on record):
    # p_gauge Pa, q_water m³/s, air_std m³/s standard air, efficiency as reported (no dissolving deducted)
    measured: dict = field(default_factory=dict)

    def make_inputs(self) -> Inputs:
        return Inputs(**self.inputs)


SITES = [
    Site(
        key="dynamic_earth",
        name="Dynamic Earth demonstrator",
        place="Sudbury, Ontario",
        years="2017",
        summary="Modern test HAC at a science centre, pumped closed loop. The best-documented one.",
        record=("Fall 5.0 m, separator 21.9 m below tailrace", "Design: 0.400 m³/s water → 244 scfm at 2.1 bar g; measured about 150 scfm at 0.400 m³/s",
                "Best efficiency 71% after the mixing-head redesign"),
        inputs=dict(head_height=5.0 + 21.9, tail_height=21.9, river_flow=0.400 / 0.85, diversion=0.85,
                    downcomer_d=0.381, riser_d=0.478, air_ratio=OPEN, chamber_d=1.5, chamber_len=3.0,
                    power_target=4500.0, water_temp=15.0, air_temp=20.0, air_rh=0.40, altitude=300.0,
                    baro_offset=0.0, air_line_len=30.0, air_line_d=4 * IN),
        documented=("head_height", "tail_height", "river_flow", "downcomer_d", "riser_d"),
        notes={
            "diversion": "a pumped loop, not a river: 0.400 m³/s to the trompe, 15% 'left' so the river check stays quiet",
            "downcomer_d": "16-inch Schedule 40 pipe (406 mm OD) → 381 mm bore",
            "riser_d": "508 mm OD Schedule 40 pipe → 478 mm bore",
            "air_ratio": _OPEN_NOTE,
            "chamber_d": "separator size not published",
            "chamber_len": "separator size not published",
            "water_temp": "indoor pumped loop, not published",
            "air_temp": "indoors",
            "air_rh": "indoors",
            "altitude": "Sudbury is about 300 m up",
            "power_target": "about 95% of what the delivered air can make (no generator was ever fitted)",
            "air_line_len": "the demonstrator had no air main",
            "air_line_d": "the demonstrator had no air main",
        },
        sources=("Millar 2018 IMVC slides", "ACEEE 2017, Millar & Muller"),
        measured=dict(p_gauge=2.1e5, q_water=0.400, air_std=150 * CFM, efficiency=0.57),
    ),
    Site(
        key="ainsworth",
        name="Ainsworth",
        place="Coffee Creek, British Columbia",
        years="1898–1911",
        summary="Taylor HAC that sent air 2–3 miles to the Kaslo mines. Closed when the mines did.",
        record=("Head about 33 m, about 1.9 m³/s of water", "2.2 Sm³/s (4,667 scfm) at 6 bar g (87 psi)",
                "431 kW of air power"),
        inputs=dict(head_height=33.0 + column(87.0), tail_height=column(87.0), river_flow=1.9 / 0.85,
                    diversion=0.85, downcomer_d=0.7, riser_d=1.2, air_ratio=OPEN, chamber_d=4.0,
                    chamber_len=12.0, power_target=150000.0, water_temp=6.0, air_temp=10.0, air_rh=0.70,
                    altitude=550.0, baro_offset=0.0, air_line_len=4000.0, air_line_d=10 * IN),
        documented=("head_height", "tail_height", "river_flow", "air_line_len"),
        notes={
            "tail_height": "6 bar g (87 psi) as a water column",
            "head_height": "33 m of head plus that column",
            "river_flow": "1.9 m³/s used, with 15% of the creek left in it",
            "diversion": "most of Coffee Creek, through a 1,354 ft wooden flume",
            "air_ratio": _OPEN_NOTE + " (record: 1.16 = 2.2 Sm³/s ÷ 1.9 m³/s)",
            "downcomer_d": "not published; 0.7 m gives the model its best air yield here",
            "riser_d": "not published",
            "chamber_d": "not published",
            "chamber_len": "not published",
            "water_temp": "mountain creek",
            "air_temp": "typical",
            "air_rh": "typical",
            "altitude": "Kootenay Lake shore is about 530 m",
            "power_target": "about 95% of what the delivered air can make (no generator was ever fitted)",
            "air_line_len": "air piped 2–3 miles to the Kaslo mines",
            "air_line_d": "not published",
        },
        sources=("ACEEE 2017 (Table 1)", "Millar 2014 review", "Cobalt Historical Society"),
        measured=dict(p_gauge=87.0 * PSI, q_water=1.9, air_std=4667 * CFM, efficiency=0.70),
    ),
    Site(
        key="magog",
        name="Dominion Cotton Mills",
        place="Magog, Quebec",
        years="1896–1953",
        summary="Charles Taylor's first commercial HAC, powering a cotton mill for 57 years.",
        record=("Head 6.58 m (21.6 ft), 2.9 m³/s of water", "155 hp of air at 52 psi", "60% efficiency"),
        inputs=dict(head_height=6.58 + column(52.0), tail_height=column(52.0), river_flow=2.9 / 0.8,
                    diversion=0.8, downcomer_d=1.0, riser_d=1.5, air_ratio=OPEN, chamber_d=3.0,
                    chamber_len=8.0, power_target=53000.0, water_temp=10.0, air_temp=10.0, air_rh=0.70,
                    altitude=210.0, baro_offset=0.0, air_line_len=100.0, air_line_d=6 * IN),
        documented=("head_height", "tail_height"),
        notes={
            "tail_height": "52 psi as a water column",
            "head_height": "6.58 m of head plus that column",
            "river_flow": "2.9 m³/s used (Millar 2014 table, units inferred); river size not published",
            "diversion": "a mill race takes most but not all of the Magog River",
            "air_ratio": _OPEN_NOTE + " (record: 155 hp at 52 psi ≈ 0.26 of the water, isothermal)",
            "downcomer_d": "sized for about 3 m/s of water; not published",
            "riser_d": "not published",
            "chamber_d": "not published",
            "chamber_len": "not published",
            "water_temp": "typical",
            "air_temp": "typical",
            "air_rh": "typical",
            "altitude": "Lake Memphremagog is about 210 m up",
            "power_target": "about 95% of what the delivered air can make (no generator was ever fitted)",
            "air_line_len": "air used in the mill next door",
            "air_line_d": "not published",
        },
        sources=("Millar 2014 review (table)", "Air Best Practices", "ACEEE 2017 (Table 1)"),
        measured=dict(p_gauge=52.0 * PSI, q_water=2.9, air_std=None, efficiency=0.60),
    ),
    Site(
        key="ragged_chutes",
        name="Ragged Chutes",
        place="Montreal River, near Cobalt, Ontario",
        years="1910–1981",
        summary="The giant: Taylor's HAC that fed the Cobalt silver mines for 72 years.",
        record=("351 ft (107 m) shaft, 9.5 ft across", "40,000 cfm at 120 psi (≈ 5,500 hp)",
                "927 ft separation tunnel; air sent through about 40 km of 24-inch pipe"),
        inputs=dict(head_height=351 * FT, tail_height=column(120.0), river_flow=23.3 / 0.8, diversion=0.8,
                    downcomer_d=9.5 * FT, riser_d=3.0, air_ratio=OPEN, chamber_d=6.0, chamber_len=927 * FT,
                    power_target=1350000.0, water_temp=8.0, air_temp=5.0, air_rh=0.70, altitude=230.0,
                    baro_offset=0.0, air_line_len=40000.0, air_line_d=24 * IN),
        documented=("head_height", "tail_height", "downcomer_d", "chamber_len", "air_line_len", "air_line_d"),
        notes={
            "tail_height": "120 psi as a water column; that puts the falls at about 74 ft",
            "head_height": "the 351 ft shaft, intake to tunnel",
            "downcomer_d": "the 9.5 ft shaft (fed by 2 intake heads of 72 × 16-inch pipes)",
            "river_flow": "23.3 m³/s used: 40,000 cfm at 120 psi needs that at the reported 82% efficiency",
            "diversion": "the Montreal River was dammed for it; share not published",
            "air_ratio": _OPEN_NOTE,
            "riser_d": "not published",
            "chamber_d": "tunnel size not published",
            "chamber_len": "the 927 ft tunnel",
            "water_temp": "northern Ontario river",
            "air_temp": "typical",
            "air_rh": "typical",
            "altitude": "Montreal River at Latchford is about 230 m up",
            "power_target": "about 95% of what the delivered air can make (no generator was ever fitted)",
            "air_line_len": "about 40 km of air main to the Cobalt mines",
            "air_line_d": "24-inch main",
        },
        sources=("Air Best Practices", "Wikipedia: Trompe", "Charles H. Taylor family blog"),
        measured=dict(p_gauge=120.0 * PSI, q_water=None, air_std=40000 * CFM, efficiency=0.82),
    ),
    Site(
        key="pactola",
        name="Pactola",
        place="design study",
        years="design",
        summary="Not a built plant: the best split of 200 ft between fall and riser on 10 cfs of water.",
        record=("Given: 200 ft from headrace to chamber, a 100 cfs river, 10% of it allowed",
                "Best split found: 135 ft riser (≈ 58 psi), 65 ft fall",
                "Model: about 47 kW of air, about 19 kW electric"),
        inputs=dict(head_height=200 * FT, tail_height=41.0, river_flow=100 * FT ** 3, diversion=0.10,
                    downcomer_d=0.45, riser_d=0.60, air_ratio=OPEN, chamber_d=2.0, chamber_len=6.0,
                    power_target=18000.0, water_temp=8.0, air_temp=6.0, air_rh=0.60, altitude=1396.0,
                    baro_offset=0.0, air_line_len=10.0, air_line_d=8 * IN),
        documented=("head_height", "river_flow", "diversion", "altitude"),
        notes={
            "head_height": "200 ft, the height available between headrace and chamber",
            "river_flow": "a 100 cfs river",
            "diversion": "only 10% may be taken: 10 cfs through the trompe",
            "tail_height": "swept 2–50 m: 41 m gave the most air (shorter wastes fall in the choke, taller leaves too little fall)",
            "downcomer_d": "best of the sizes tried at this riser (about 1.8 m/s of water)",
            "riser_d": "best of the sizes tried",
            "air_ratio": _OPEN_NOTE,
            "chamber_d": "sized so the bubbles separate",
            "chamber_len": "sized so the bubbles separate",
            "power_target": "about 95% of what the delivered air can make",
            "altitude": "normal pool 4,580 ft (1,396 m), Reclamation",
            "water_temp": "estimate: a cold deep release below a trout tailwater; no temperature found",
            "air_temp": "estimate: Black Hills yearly average at that height",
            "air_line_len": "generator next to the plant",
            "air_line_d": "wide enough to lose almost nothing",
        },
        sources=("TrompeTek sweep, December 2026",),
        measured=dict(p_gauge=None, q_water=None, air_std=None, efficiency=None),
    ),
]
SITE = {s.key: s for s in SITES}

for _s in SITES:
    assert set(_s.inputs) == set(SPEC), f"{_s.key}: every input needs a value"
    for _k, _v in _s.inputs.items():
        assert SPEC[_k].lo <= _v <= SPEC[_k].hi, f"{_s.key}.{_k} = {_v} is outside its range"
