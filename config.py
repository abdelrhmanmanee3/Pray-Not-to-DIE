"""Every tunable value of the game, plus the one LAYOUT table.

Time unit of the simulation = 1 tick (one unit of CPU time).
Screen positions are in the fixed 1920x1080 internal resolution.
"""
import os

# --------------------------------------------------------------------------
# Simulation (engine) values - used by core/, which never imports pygame
# --------------------------------------------------------------------------
WAVE_LENGTH = 40               # ticks per wave
WAVE_SIZE = 8                  # patients per wave

SHORT_BURST = (2, 4)           # inclusive ranges
LONG_BURST = (6, 9)
# Death rule (starvation taken to the extreme): a patient whose treatment has
# not STARTED within `deadline` ticks of arrival dies. Each patient draws its
# deadline from this range; the engine applies it every tick.
DEADLINE_RANGE = (5, 20)
DEADLINE_TIGHTEN_PER_WAVE = 2  # from wave 3 on, the max deadline drops by this per wave
ARRIVAL_RANGE = (0, 25)        # must stay < WAVE_LENGTH
PRIORITY_RANGE = (1, 5)        # engine value: 1 = most urgent
# The UI shows priority as gems: more gems = more urgent, so gems = 6 - priority.
PRIORITY_PIPS_MAX = 5

# Mode 2: when the player interrupts the running patient, the doctor loses this
# many ticks switching patients (an OS context switch costs CPU time too).
CONTEXT_SWITCH_TICKS = 1

# --------------------------------------------------------------------------
# Run, scoring and ranking
# --------------------------------------------------------------------------
TOTAL_WAVES = 4                # the run ends after this wave; deaths never end it
RUN_SEED = None                # None = new random run every time, int = fixed run

# score = 100 * optimal_avg_wait / player_avg_wait, capped at 100.
# Optimal = SJF if the run was non-preemptive, SRTF if it preempted.
SCORE_MAX = 100
OPTIMAL_NON_PREEMPTIVE = "SJF"
OPTIMAL_PREEMPTIVE = "SRTF"
# Deductions only count what the optimal algorithm would have avoided on the
# same patients (some deaths are unavoidable with these patient mixes).
DEATH_PENALTY = 10             # per death beyond the optimal run's deaths
STARVATION_THRESHOLD = 12      # a survivor who waited longer than this starved
STARVATION_PENALTY = 5         # per starved survivor beyond the optimal run's count
STAR_THRESHOLDS = (90, 70, 50) # 3, 2, 1 stars

# "Most efficient algorithm" on the final screen: lowest value wins,
# compared in this order (ties go to the next key, then to the list order).
EFFICIENCY_ORDER = ("avg_waiting", "avg_turnaround", "deaths")

# --------------------------------------------------------------------------
# Window and loop
# --------------------------------------------------------------------------
TITLE = "Pray Not to DIE"
INTERNAL_SIZE = (1920, 1080)   # everything is drawn at this size, then scaled
WINDOW_SIZE = (1280, 720)      # starting window size (resizable)
FPS = 60
FIXED_DT = 1 / 60              # fixed update step in seconds
SMOOTH_SCALING = True          # smoothscale when the window is not 1920x1080

# --------------------------------------------------------------------------
# Assets
# --------------------------------------------------------------------------
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(ROOT_DIR, "assets")
FONT_FILE = "fonts/Jersey10-Regular.ttf"     # Jersey 10, OFL 1.1, see assets/fonts/OFL.txt
FONT_SCALE = 1.3                             # Jersey 10 runs small: sizes in code are scaled by this
MENU_BACKGROUND = "Launch screen.jpeg"

# Magenta key-out for AI sheets with a #FF00FF background.
KEY_COLOR = (255, 0, 255)
KEY_TOLERANCE = 60             # per channel
KEY_ERODE_PX = 1               # also clear this many px around keyed areas (kills pink fringe)

# Bed strips that exist: one folder per character, numbered frames <name>_<n>.png.
# Frame 1 = sick, last frame = healed, frames between = healing transition.
CHARACTERS_DIR = "character_frames"
CHARACTERS = ["Baker", "Boy", "Farmer", "Grandma", "Grandma_2", "Grandpa",
              "Gym_man", "Kid", "Kid_2", "Pregnant", "Worker", "engineer",
              "fa7l", "fa7l_2", "fa7l_3", "women"]
BED_FRAME_COUNT = 8            # frames per bed strip (the brief planned 10)
BED_FRAME_COUNT_OVERRIDE = {"Grandma": 6}   # AI sheets are often off: fix here

# Sprite sheets from the brief that are not in the repo yet. The slicer reads
# them with this config the day they are added; until then a placeholder shows.
SHEETS = {
    "patients": {"file": "sheets/patients.png", "frame": (16, 32), "cols": 20,
                 "rows": 32, "spacing": (0, 0), "margin": (0, 0), "key": True},
}
# Doctor: one PNG per frame in assets/Doctor (tightly cropped, widths differ),
# drawn anchored at the feet. animation -> (frame files, frames per second at 1x).
DOCTOR_DIR = "Doctor"
DOCTOR_SCALE = 2               # integer, nearest-neighbour: keeps the pixel art crisp
DOCTOR_ANIMS = {
    "walk_down":  (["01_walk_down_1", "02_walk_down_2", "03_walk_down_3", "04_walk_down_4"], 8),
    "walk_left":  (["05_walk_left_1", "06_walk_left_2", "07_walk_left_3", "08_walk_left_4"], 8),
    "walk_right": (["09_walk_right_1", "10_walk_right_2", "11_walk_right_3", "12_walk_right_4"], 8),
    "walk_up":    (["13_walk_up_1", "14_walk_up_2", "15_walk_up_3", "16_walk_up_4"], 8),
    "idle":       (["17_idle_front_1", "18_idle_front_2"], 2),
    "sitting":    (["19_sitting_at_desk"], 1),
    "examining":  (["20_examining_stethoscope_1", "21_examining_stethoscope_2"], 3),  # faces left, at the bed
    "writing":    (["22_writing_clipboard_1", "23_writing_clipboard_2"], 3),          # context switch
    "watch":      (["24_checking_watch"], 1),                                         # nobody to treat
    "cheering":   (["25_cheering"], 1),
    "facepalm":   (["26_facepalm"], 1),
    "running":    (["27_running_1", "28_running_2"], 6),
}
DOCTOR_WALK_SPEED = 600        # px per second at 1x

PATIENT_SHEET_FRAMES = {"walk_down": (0, 4), "walk_left": (4, 4), "walk_right": (8, 4),
                        "walk_up": (12, 4), "idle": (16, 1), "sitting": (17, 1),
                        "in_bed": (18, 1), "death": (19, 1)}   # (first column, count)

# --------------------------------------------------------------------------
# Animation
# --------------------------------------------------------------------------
BREATH_PERIOD = 2.4            # seconds per breath (sick loop, done in code)
BREATH_SQUASH = 0.015          # vertical scale change while breathing
HEAL_ANIM_SECONDS = 1.4        # healing sequence plays once in this time
DEATH_FADE_SECONDS = 1.0

# --------------------------------------------------------------------------
# Screens
# --------------------------------------------------------------------------
INSPECT_SECONDS = 20           # countdown on the inspect screen
SECONDS_PER_TICK = 0.75        # real seconds per engine tick at 1x
SPEEDS = (1, 2, 4)             # speed choices; pause is separate
SIM_END_DELAY = 1.5            # seconds to linger on the finished room
MENU_FADE_SECONDS = 1.2
BAT_INTERVAL = (9.0, 20.0)     # seconds between bats on the menu
FOG_LAYERS = 5

WAVE_TITLES = {1: "SHORT TREATMENTS", 2: "LONG TREATMENTS"}
WAVE_TITLE_DEFAULT = "MIXED TREATMENT TIMES"

ALGORITHMS = [  # (engine name, button title, description, preemptive)
    ("FCFS", "FCFS", "Treat in order of arrival", False),
    ("SJF", "SJF", "Shortest treatment goes first", False),
    ("SRTF", "SRTF", "Least time left goes first", True),
    ("Priority", "PRIORITY (NP)", "Most urgent first, no interruption", False),
    ("Preemptive Priority", "PRIORITY (P)", "Urgent patients can interrupt", True),
]
MODE_WATCH = "watch"           # Mode 1: the chosen algorithm runs automatically
MODE_PLAY = "play"             # Mode 2: the player picks who is treated

# --------------------------------------------------------------------------
# Colours
# --------------------------------------------------------------------------
C_BG = (14, 12, 22)
C_WOOD = (64, 42, 28)
C_WOOD_DARK = (40, 26, 18)
C_WOOD_LIGHT = (86, 58, 38)
C_IRON = (46, 46, 52)
C_IRON_LIGHT = (120, 120, 130)
C_PARCHMENT = (228, 208, 164)
C_PARCHMENT_EDGE = (150, 112, 72)
C_INK = (52, 34, 24)
C_CREAM = (246, 232, 196)
C_GLOW = (255, 190, 110)
C_GREEN = (90, 220, 120)
C_GREEN_DARK = (30, 90, 50)
C_RED = (220, 60, 50)
C_BLUE = (110, 160, 240)
C_GREY = (120, 116, 112)
C_IDLE = (40, 38, 46)
PIP_COLORS = {1: (70, 190, 90), 2: (70, 190, 90), 3: (235, 165, 50),
              4: (235, 120, 40), 5: (215, 50, 45)}
PIP_EMPTY = (120, 110, 100)
PATIENT_COLORS = [(214, 92, 92), (92, 152, 214), (120, 190, 100), (220, 170, 70),
                  (170, 110, 210), (90, 200, 190), (230, 130, 180), (160, 140, 110)]

# --------------------------------------------------------------------------
# LAYOUT: every screen position in one table (x, y, w, h) or (x, y)
# --------------------------------------------------------------------------
LAYOUT = {
    "menu": {
        "start": (791, 837, 336, 80),    # over the baked START GAME sign
        "exit": (830, 938, 258, 67),     # over the baked EXIT sign
        "fog_band": (0, 560, 1920, 520),
        "bat_band": (60, 260),           # y range of the bat's flight
    },
    "inspect": {
        "header": (0, 0, 1920, 128),
        "wave": (40, 22), "wave_sub": (40, 74),
        "title": (960, 4), "title_sub": (960, 84),
        "watch": (1580, 64), "timer": (1880, 14),
        "progress": (30, 138, 1860, 26),
        "card_origin": (40, 186), "card_size": (440, 270), "card_gap": (20, 20),
        "card_bed": (18, 64, 170, 192),   # inside a card
        "card_label_x": 206, "card_value_right": 420,
        "card_rows": (78, 132, 200),      # AT, BT, PR rows inside a card
        "algo_label": (40, 768), "algo_hint": (1880, 772),
        "algo_origin": (40, 812), "algo_size": (352, 150), "algo_gap": 15,
        "bottom": (0, 980, 1920, 100),
        "hint": (40, 996),
        "mode": (700, 992, 560, 70),
        "start_now": (1560, 992, 320, 70),
    },
    "sim": {
        "room": (30, 30, 1380, 770),
        "bed_x": (202, 547, 892, 1237),   # bed centres, 4 per row
        "bed_y": (410, 770),              # bed bottoms, 2 rows
        "bed_width": 128,
        "doctor_offset": (100, -40),      # feet position, from a bed's bottom-centre
        "doctor_home": (720, 500),
        "stats": (1440, 30, 450, 770),
        "gantt": (30, 820, 1860, 150),
        "controls": (30, 988, 1860, 76),
        "speed_buttons": (1090, 996, 110, 60),   # first button, then step right
        "speed_step": 125,
    },
    "results": {
        "title": (960, 30),
        "stats": (60, 130, 860, 430),
        "score": (960, 130, 900, 430),
        "gantt_player": (60, 600, 1800, 160),
        "gantt_optimal": (60, 790, 1800, 160),
        "continue": (1560, 992, 320, 70),
    },
    "summary": {
        "title": (960, 40),
        "table": (210, 170, 1500, 600),
        "totals": (960, 830),
        "next": (1560, 992, 320, 70),
    },
    "final": {
        "title": (960, 40),
        "table": (210, 170, 1500, 560),
        "verdict": (960, 790),
        "menu": (1200, 992, 320, 70),
        "exit": (1560, 992, 320, 70),
    },
    "debug": {
        "origin": (40, 90), "cell": (440, 238), "cols": 4,
        "sprite_width": 70, "sprite_step": 100,
        "doctor_origin": (200, 400), "doctor_step": (300, 420), "doctor_cols": 6,
    },
}
