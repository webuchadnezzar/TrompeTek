"""Retro palette: black background, green text and earth, colour for meaning."""
BG = "#000000"
FG = "#33ff33"          # main text
DIM = "#1c9c1c"         # secondary text
EARTH = "#062a0c"       # ground fill
EARTH_LINE = "#156b24"  # strata
GRASS = "#33ff33"       # ground surface line
WATER = "#2a7fff"
WATER_DEAD = "#3a5470"
WATER_LIGHT = "#7fb8ff"
AIR = "#e8f4ff"
POCKET = "#18283a"
PIPE = "#a8a8a8"
AMBER = "#ffb000"       # gauge, friction (not a severity colour)
ORANGE = "#ff8000"      # WARN
VALUE = "#33ff33"       # every variable's value on screen (bold)
LABEL = "#ffe14d"       # the text that accompanies a value
YELLOW = "#ffe14d"
RED = "#ff4040"
CYAN = "#40e0ff"
GREY = "#6a6a6a"
WHITE = "#ffffff"

SEVERITY_COLOUR = {"FAIL": RED, "WARN": ORANGE, "INFO": CYAN}

FONT = ("Menlo", 13)
FONT_SMALL = ("Menlo", 11)
FONT_TINY = ("Menlo", 9)
FONT_BIG = ("Menlo", 16, "bold")
FONT_B = ("Menlo", 13, "bold")
FONT_SMALL_B = ("Menlo", 11, "bold")
FONT_TINY_B = ("Menlo", 9, "bold")

# time dilation steps (× real time) for the animation; [ and ] step through them
TIME_SCALES = (0.25, 0.5, 1, 1.25, 1.5, 2, 3, 5, 10, 25, 50)
