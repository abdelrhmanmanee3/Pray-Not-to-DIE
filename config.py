"""Every tunable value of the game, plus the one LAYOUT table.

Time unit of the simulation = 1 tick (one unit of CPU time).
Screen positions are in the fixed 1920x1080 internal resolution.
"""
import os
import sys

# --------------------------------------------------------------------------
# Simulation (engine) values - used by core/, which never imports pygame
# --------------------------------------------------------------------------
WAVE_LENGTH = 50               # ticks per wave (raised from 40: walking costs time)
WAVE_SIZE = 8                  # patients per wave

PRIORITY_RANGE = (1, 5)        # engine value: 1 = most urgent

# Death rule (starvation taken to the extreme): a patient whose treatment has
# not STARTED within `deadline` ticks of arrival dies; the engine applies it every tick.

# The waves, designed on purpose (data, read by core/wave_gen.py). Per wave:
#   arrivals   ("spread", first, last) = evenly spaced (+-1 tick of jitter),
#              ("random", first, last) = anywhere in that range
#   bursts     treatment time range (inclusive)
#   priorities drawn from this list; repeat a value to make it more likely
#   deadline   death threshold range: ticks a patient can wait for treatment to START
#   special    fixed patients that replace random ones (the lesson of the wave)
#   teaches    the algorithm the wave title hints at (highlighted on the inspect screen)
# Patients are renumbered by arrival time, and the first always arrives at t=0.
WAVES = [
    {"title": "FIRST DAY",
     "hint": "Patients come one at a time. Even FCFS looks fine today.",
     "arrivals": ("spread", 0, 30), "bursts": (3, 5), "priorities": (1, 2, 3, 4, 5),
     "deadline": (18, 28), "special": [], "teaches": "FCFS"},
    {"title": "CONVOY",
     "hint": "One long case arrives first. Will everyone wait behind it?",
     "arrivals": ("random", 1, 5), "bursts": (1, 2), "priorities": (2, 3, 4),
     "deadline": (18, 30), "special": [{"arrival": 0, "burst": 10, "priority": 3}], "teaches": "SRTF"},
    {"title": "STARVATION",
     "hint": "Urgent cases keep coming. The 1-gem patient may wait forever.",
     "arrivals": ("spread", 0, 24), "bursts": (3, 5), "priorities": (1, 1, 2),
     "deadline": (16, 24), "special": [{"arrival": 1, "burst": 3, "priority": 5, "deadline": 45}],
     "teaches": "Priority"},
    {"title": "RUSH HOUR",
     "hint": "Everyone arrives at once. Shortest first keeps the queue moving.",
     "arrivals": ("random", 0, 2), "bursts": (1, 6), "priorities": (1, 2, 3, 4, 5),
     "deadline": (20, 34), "special": [], "teaches": "SJF"},
]
# The UI shows priority as gems: more gems = more urgent, so gems = 6 - priority.
PRIORITY_PIPS_MAX = 5

# Mode 2: when the player interrupts the running patient, the doctor loses this
# many ticks switching patients (an OS context switch costs CPU time too).

# --------------------------------------------------------------------------
# Run, scoring and ranking
# --------------------------------------------------------------------------
TOTAL_WAVES = len(WAVES)       # 4 (user decision). No losing: the run always ends in VICTORY
                               # after the last wave; GAME_OVER only when the player leaves a run
RUN_SEED = None                # None = new random run every time, int = fixed run

# score = 100 * optimal_avg_wait / player_avg_wait, capped at 100.
# Optimal = SJF if the run was non-preemptive, SRTF if it preempted.
SCORE_MAX = 100
OPTIMAL_NON_PREEMPTIVE = "SJF"
OPTIMAL_PREEMPTIVE = "SRTF"
# Deductions only count what the optimal algorithm would have avoided on the
# same patients (some deaths are unavoidable with these patient mixes).
# Deductions count only what goes beyond the optimal run on the same patients
# (user decision: playing exactly like SJF/SRTF always scores 100).
DEATH_PENALTY = 10             # per death beyond the optimal run's deaths
STARVATION_LIMIT = 12          # a survivor who waited longer than this starved
STARVATION_PENALTY = 5         # per starved survivor beyond the optimal run's count
CRITICAL_PRIORITY = 1          # PR 1 = most urgent (5 gems) = critical
CRITICAL_PENALTY = 5           # per critical patient left waiting while a less urgent one
                               # was treated, beyond the optimal run's count
SCORE_FLOOR = 0                # a wave score never goes below this

# Plain-language explanations after each wave (core/explain.py)
TIME_UNIT = "ticks"            # the word used for simulation time in every sentence
EXPLAIN_MAX = 3                # at most this many insights per wave, biggest impact first
EXPLAIN_MIN_GAIN = 0.5         # "X would have cut your waiting" only if it saves at least this (avg)
CONVOY_MIN_TICKS = 4           # convoy: a patient waited at least this long behind longer patients
STARVATION_MIN_OVERTAKERS = 2  # starvation: at least this many later, more urgent patients went first
STAR_THRESHOLDS = (90, 70, 50) # 3, 2, 1 stars

# "Most efficient algorithm" on the final screen: lowest value wins,
# compared in this order (ties go to the next key, then to the list order).
EFFICIENCY_ORDER = ("avg_waiting", "avg_turnaround", "deaths")

# --------------------------------------------------------------------------
# Window and loop
# --------------------------------------------------------------------------
TITLE = "Pray Not to DIE"
INTERNAL_SIZE = (1920, 1080)   # everything is drawn at this size, then scaled
WINDOW_SIZE = (1280, 720)      # starting window, times the Windows scaling (125% -> 1600x900)
WINDOW_SCREEN_FILL = 0.9       # ...but never more than this share of the screen
DPI_AWARE = True               # Windows: use real screen pixels; without it Windows stretches
                               # the whole game on screens set to 125%/150% scaling (blurry)
FPS = 60
FIXED_DT = 1 / 60              # fixed update step in seconds
SMOOTH_SCALING = True          # smoothscale for odd window sizes; exact 2x/3x is always
                               # drawn with hard pixels (nearest-neighbour), which is sharper
FONT_ANTIALIAS = False         # False = hard pixel edges, right for a pixel font

# --------------------------------------------------------------------------
# Assets
# --------------------------------------------------------------------------
# In the PyInstaller exe the bundled files are unpacked to a temporary folder
# (sys._MEIPASS) that is deleted on exit, so the save and settings files go next
# to the exe instead. From source, both are this folder.
FROZEN = getattr(sys, "frozen", False)
ROOT_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.dirname(sys.executable) if FROZEN else ROOT_DIR
ASSET_DIR = os.path.join(ROOT_DIR, "assets")
SAVE_FILE = os.path.join(DATA_DIR, "save.json")   # the run in progress (deleted when it ends)
ICON_FILE = "icon.png"                       # window icon; the exe uses assets/icon.ico
FONT_FILE = "fonts/Jersey10-Regular.ttf"     # Jersey 10, OFL 1.1, see assets/fonts/OFL.txt
FONT_SCALE = 1.3                             # Jersey 10 runs small: sizes in code are scaled by this
MENU_BACKGROUND = "launch_screen.png"        # 2x upscale (2752x1536); drawn at INTERNAL_SIZE, so
                                             # LAYOUT["menu"] click zones (1920x1080 px) need no edits
MAP_IMAGE = "map/hospital_map_up.png"        # SIM background: 2x upscale (2688x1512) of the old
                                             # 1344x756 map. LAYOUT["map"] keeps the OLD 1344x756
                                             # pixel space, so any same-picture upscale needs no layout edits.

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
# The bed art has transparent space and faint glow around the bed itself. The frames
# are cropped to the solid bed (alpha >= BED_SOLID_ALPHA; the glow above it is kept)
# and scaled so the bed is BED_COVER x the map bed's width: it then hides the bed
# painted on the map underneath (very visible once a patient dies and turns grey).
BED_SOLID_ALPHA = 200
BED_COVER = 1.08
BED_DROP = 4                   # px: drawn this much lower, so it also hides the map bed's footboard

# Sprite sheets from the brief that are not in the repo yet. The slicer reads
# them with this config the day they are added; until then a placeholder shows.
SHEETS = {
    "patients": {"file": "sheets/patients.png", "frame": (16, 32), "cols": 20,
                 "rows": 32, "spacing": (0, 0), "margin": (0, 0), "key": True},
}
# Doctor: one PNG per frame in assets/Doctor (tightly cropped, widths differ),
# drawn anchored at the feet. animation -> (frame files, frames per second at 1x).
DOCTOR_DIR = "Doctor"
DOCTOR_SCALE = 1               # integer, nearest-neighbour: keeps the pixel art crisp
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
DOCTOR_SPEED = 300             # map pixels per tick; walking time = context-switch cost

PATIENT_SHEET_FRAMES = {"walk_down": (0, 4), "walk_left": (4, 4), "walk_right": (8, 4),
                        "walk_up": (12, 4), "idle": (16, 1), "sitting": (17, 1),
                        "in_bed": (18, 1), "death": (19, 1)}   # (first column, count)

# Patient walk cycles. tools/split_walk_sheets.py cuts the AI walk sheets into
# assets/patients_walk/<name>/walk_<dir>_<n>.png (tight crop, transparent,
# like the doctor's frames). Walking left = walking right, flipped in code.
PATIENT_WALK_DIR = "patients_walk"
WALK_SHEET_ROWS = ["walk_down", "walk_right", "walk_up"]   # row order on every sheet
WALK_SHEET_COLS = 4                                        # Higgsfield sheets: 3 x 4
WALK_SHEET_COLS_OVERRIDE = {"Grandma_2": 2, "Kid_2": 2, "Worker": 2, "women": 2,
                            "fa7l": 2, "fa7l_2": 2, "fa7l_3": 2}   # Gemini sheets: 3 x 2
# Columns to keep, counted from 1, where an AI sheet drew a wrong frame (the doctor,
# or the wrong facing). Anything not listed keeps every column.
WALK_SHEET_GOOD_FRAMES = {
    "Baker":   {"walk_right": [1, 2, 3]},
    "Boy":     {"walk_right": [3, 4], "walk_up": [3, 4]},
    "Farmer":  {"walk_right": [3, 4]},
    "Grandma": {"walk_right": [1, 2, 4]},
    "Kid":     {"walk_right": [2, 3, 4]},
}
PATIENT_WALK_SPEED = 260       # map pixels per tick (the doctor walks 300). Cosmetic only:
                               # a patient sets off early enough to lie down exactly at their AT
PATIENT_WALK_CYCLE = 0.6       # seconds at 1x for one full cycle (left step + right step)
PATIENT_WALK_BOB = 2           # px: small bounce per step (some sheets barely move the legs)
PATIENT_WALK_SPREAD = (10, 6)  # px: patients sharing a corridor walk side by side, not on top
PATIENT_WALK_HEIGHT = 85       # px, same as the doctor's frames
PATIENT_WALK_HEIGHT_OVERRIDE = {"Kid": 66, "Kid_2": 66}     # children are shorter
# Background test for the walk sheets. Their "magenta" drifts (e.g. (251,54,242),
# (252,28,200), grid lines (223,19,174)), too far for KEY_TOLERANCE, so a pixel is
# background when red and blue are both high and green is far below both.
WALK_KEY_MIN_RED = 150
WALK_KEY_MIN_BLUE = 140
WALK_KEY_GREEN_RATIO = 0.4     # green < this * min(red, blue)

# --------------------------------------------------------------------------
# Animation
# --------------------------------------------------------------------------
BREATH_PERIOD = 2.4            # seconds per breath (sick loop, done in code)
BREATH_SQUASH = 0.015          # vertical scale change while breathing
HEAL_ANIM_SECONDS = 1.4        # healing sequence plays once in this time
HEALED_FADE_DELAY = 0.8        # seconds a healed patient stays in bed after the healing sequence
HEALED_FADE_SECONDS = 1.2      # ...then fades out (discharged): the bed is empty again
DEATH_FADE_SECONDS = 1.0

# --------------------------------------------------------------------------
# Screens
# --------------------------------------------------------------------------
INSPECT_SECONDS = 20           # countdown on the inspect screen
SECONDS_PER_TICK = 0.75        # real seconds per engine tick at 1x
SPEEDS = (1, 2, 4)             # speed choices; pause is separate
SIM_END_DELAY = 1.5            # seconds to linger on the finished room
MENU_FADE_SECONDS = 1.2
FADE_SECONDS = 0.35            # cross-fade between any two screens
ENDING_LINES = [               # VICTORY: (minimum total stars, line); the first that fits is shown
    (11, "Legendary shift. The Reaper went home hungry."),
    (8, "A good night. Most of the town will wake up tomorrow."),
    (4, "You made it to morning. Some beds are empty now."),
    (0, "The night is over. The Reaper is still smiling."),
]
BAT_INTERVAL = (9.0, 20.0)     # seconds between bats on the menu
FOG_LAYERS = 5
MENU_REAPER = {                # the living Reaper on the launch screen (positions: LAYOUT["menu"])
    "breath_seconds": 4.5,     # one slow breath: shadow darkens and eyes brighten together
    "sway_seconds": 7.0,
    "shadow_alpha": (40, 130),  # dark aura over his robe, light -> dark
    "shadow_sway_px": 14,
    "smoke_per_second": 9,
    "smoke_life": (2.5, 4.5),  # seconds
    "smoke_vx": (-55, -15),    # px/s: drifts left, away from the hospital
    "smoke_vy": (-30, -5),     # ...and up
    "smoke_sizes": (22, 30, 40, 52, 64, 78),   # puff radius as it ages
    "smoke_color": (14, 8, 24),
    "smoke_alpha": 230,
    "eye_color": (90, 220, 255),
    "eye_glow_scale": 3,       # glow radius = eye radius x this
    "face_glow_radius": 120,
    "eye_base": 0.55,          # eye brightness = base + breath (0..1) x eye_breath + flare + hover
    "eye_breath": 0.3,
    "flare_every": (4.0, 9.0), # seconds between flares
    "flare_seconds": 0.8,
    "flare_boost": 0.7,
    "hover_boost": {"start": 0.25, "exit": 0.6, "continue": 0.25},   # he notices
    "look_px": 3,              # how far the eyes' glow follows the mouse
}

# --------------------------------------------------------------------------
# Polish (Phase 6): every effect can be switched off here. Feel only: none of
# these touch scheduling or scoring.
# --------------------------------------------------------------------------
FX = {
    "sound": True,             # sound effects
    "music": True,             # menu and wave music loops
    "ui_sounds": True,         # hover and click on buttons
    "heal_glow": True,         # green glow + sparkles around a healed bed
    "death_flicker": True,     # red flicker on the screen edges when someone dies
    "reaper_hand": True,       # the Reaper's hand reaches over the bed of the dead
    "reaper_eyes": True,       # HUD corner: his eyes come closer as the run's health drops
    "transitions": True,       # cross-fade between all screens
    "menu_fog": True,          # drifting fog on the main menu
    "menu_bats": True,         # a rare bat across the menu sky
    "menu_reaper": True,       # menu Reaper: breathing shadow, robe smoke, glowing eyes
    "floating_text": True,     # "Healed!" / "Lost..." rising above the bed
    "screen_shake": True,      # short shake when a patient dies
    "tooltips": True,          # inspect: hover an algorithm sign for its cheat-sheet lines
    "loading_screen": True,    # progress bar while the art is loaded at start-up
}
FLOAT_TEXT_SECONDS = 1.3
FLOAT_TEXT_RISE = 60           # px it rises while fading
SHAKE_SECONDS = 0.35
SHAKE_PX = 7
TOOLTIP_DELAY = 0.35           # seconds of hovering before the tooltip shows
HEAL_FX_SECONDS = 1.6
HEAL_SPARKLES = 14
DEATH_FLICKER_SECONDS = 0.9
DEATH_FLICKER_DEPTH = 120      # px of red at the screen edges
REAPER_HAND_SECONDS = 2.2      # reach in (open) -> grab (closes) -> pull back out
REAPER_HAND_SCALE = 1.6        # size of the code-drawn placeholder hand (used if the art is missing)
REAPER_HAND_IMAGES = ("fx/reaper_hand_open.png", "fx/reaper_hand_closed.png")   # tools/cut_reaper_arm.py
REAPER_HAND_HEIGHT = 130       # px, the cut arm images
REAPER_HAND_GRAB = (0.30, 0.70)   # point of the hand in the image (fractions) placed on the patient
REAPER_HAND_REACH = 110        # px the arm travels in from the top-right
REAPER_EYES = (20, 84, 230, 150)           # HUD corner box (over the forest, no bed there)
REAPER_FULL_LOSS = 0.5         # eyes fully close when this share of the run's patients is lost

# Sound and music (game/audio.py). Files go in assets/audio; a missing file is
# simply silent (listed once in the console). Sources must go in CREDITS.md.
AUDIO_DIR = "audio"
SOUNDS = {                     # name used in code -> file in assets/audio
    "menu_music": "beepbox_song.wav",    # loop (same song on every screen for now)
    "wave_music": "beepbox_song.wav",    # loop; same file = keeps playing, no restart
    "click": "ui_click.ogg",             # Kenney Interface Sounds: click_002
    "hover": "ui_hover.ogg",             # Kenney Interface Sounds: select_008
    "select": "bed_select.ogg",          # Mode 2: a patient was chosen (select_007)
    "footstep": "footstep.ogg",          # doctor walking, quiet (Kenney RPG Audio: footstep09)
    "treatment": "treatment_loop.wav",   # loops while treating (glass_001 + silence, 1.2 s)
    "heal": "heal_chime.ogg",            # Kenney Interface Sounds: confirmation_001
    "death": "death_toll.ogg",           # Kenney Interface Sounds: error_004
    "wave_win": "wave_win.ogg",          # Kenney Music Jingles: jingles_NES12
    "wave_fail": "wave_fail.ogg",        # Kenney Music Jingles: jingles_NES11
    "tick": "countdown_tick.ogg",        # inspect timer, last seconds (tick_001)
}
MUSIC = ("menu_music", "wave_music")   # streamed and looped with pygame.mixer.music
SOUND_GAIN = {"click": 0.5, "hover": 0.25, "select": 0.5, "footstep": 0.35,   # per sound, 0-1:
              "treatment": 0.3, "heal": 0.5, "death": 0.55, "tick": 0.5,     # kept a little above
              "wave_win": 0.8, "wave_fail": 0.8,                             # the quiet music
              "menu_music": 0.45, "wave_music": 0.45}   # background song kept quiet under the effects
STATE_MUSIC = {"MENU": "menu_music", "INSPECT": "menu_music", "RESULTS": "menu_music",
               "WAVE_SUMMARY": "menu_music", "VICTORY": "menu_music", "GAME_OVER": "menu_music",
               "SIM": "wave_music"}  # screens not listed keep whatever is playing
MUSIC_FADE_MS = 600
FOOTSTEP_INTERVAL = 0.3        # real seconds between footsteps at 1x
COUNTDOWN_TICKS = 5            # inspect: tick sound for the last N seconds
WAVE_WIN_MIN_STARS = 1         # results: win jingle from this many stars, else the fail sting

# Player settings, saved between sessions (game/settings.py)
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
SETTINGS_DEFAULT = {"master": 0.8, "music": 0.6, "effects": 0.8, "muted": False,
                    "fullscreen": False, "hint": False}   # hint: Mode 2 shows the optimal next pick
VOLUME_STEP = 0.1              # arrow keys on the settings screen


# "How it works" cheat sheet: per algorithm, 2 lines, strength, weakness.
ALGO_HELP = {
    "FCFS": (("Patients are treated in the order they arrive.", "Nobody can cut the line."),
             "Simple and fair: nobody is skipped.",
             "Short cases get stuck behind long ones (convoy effect)."),
    "SJF": (("When the doctor is free, the patient with the", "shortest treatment goes next."),
            "Lowest average waiting when nobody can interrupt.",
            "Long cases can wait a very long time."),
    "SRTF": (("Like SJF, but a newcomer who needs less time", "than what is left interrupts the doctor."),
             "Lowest average waiting time overall.",
             "Many switches (walking); long cases can starve."),
    "Priority": (("The most urgent patient goes first (PR 1 =", "5 gems), but nobody is interrupted."),
                 "Urgent patients are not left waiting long.",
                 "Low-priority patients can starve."),
    "Preemptive Priority": (("A more urgent arrival interrupts", "the doctor right away."),
                            "Critical patients are seen immediately.",
                            "Most starvation and more switches."),
}
# Tiny example run by the real engine for the mini Gantt on each card (no walking).
# (arrival, treatment, priority). Chosen so all five algorithms give different charts.
CHEATSHEET_EXAMPLE = [(0, 3, 1), (1, 1, 4), (2, 2, 3), (4, 1, 2)]

ALGORITHMS = [  # (engine name, button title, description, preemptive)
    ("FCFS", "FCFS", "Treat in order of arrival", False),
    ("SJF", "SJF", "Shortest treatment goes first", False),
    ("SRTF", "SRTF", "Least time left goes first", True),
    ("Priority", "PRIORITY (NP)", "Most urgent first, no interruption", False),
    ("Preemptive Priority", "PRIORITY (P)", "Urgent patients can interrupt", True),
]
MODE_WATCH = "watch"           # Mode 1: the chosen algorithm runs automatically
MODE_PLAY = "play"             # Mode 2: the player picks who is treated
MODE2_PREEMPTION_FROM_WAVE = 3 # Mode 2: from this wave on, clicking a bed while the doctor is
                               # busy interrupts him (preemptive, compared with SRTF); earlier
                               # waves only queue who is next (non-preemptive, compared with SJF)
TOAST_SECONDS = 1.6            # how long an invalid-click message stays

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
C_WALK = (150, 150, 150)       # Gantt: doctor walking (context switch)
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
        "continue": (300, 843, 440, 80), # code-drawn sign, only when a saved run exists
        "settings": (1300, 958, 300, 66),# code-drawn sign (clear of the doctor in the art)
        "exit": (830, 938, 258, 67),     # over the baked EXIT sign
        "fog_band": (0, 560, 1920, 520),
        "bat_band": (60, 260),           # y range of the bat's flight
        "reaper_eyes": [(820, 210, 16), (871, 219, 12)],   # x, y, radius of each eye in the art
        "reaper_face": (835, 235),
        "reaper_shadow": (300, 120, 560, 760),             # dark aura box over his robe
        "reaper_smoke": [(470, 230), (430, 300), (450, 380), (480, 440), (500, 520),
                         (460, 640), (400, 720), (470, 780), (560, 800)],   # robe's outer wisps
    },
    "inspect": {
        "header": (0, 0, 1920, 128),
        "strip": (300, 18, 48, 52, 8),    # wave progress boxes after "WAVE X/4": x, y, w, h, gap
        "wave": (40, 22), "wave_sub": (40, 74),
        "title": (960, 4), "title_sub": (960, 84),
        "watch": (1580, 64), "timer": (1880, 14),
        "progress": (30, 138, 1860, 26),
        "card_origin": (40, 186), "card_size": (440, 270), "card_gap": (20, 20),
        "card_bed": (18, 64, 170, 192),   # inside a card
        "card_label_x": 206, "card_value_right": 420,
        "card_rows": (78, 132, 200),      # AT, BT, PR rows inside a card
        "algo_label": (40, 768), "algo_hint": (1290, 762),
        "help_button": (1320, 752, 560, 50),  # HOW IT WORKS [H]
        "algo_origin": (40, 812), "algo_size": (352, 150), "algo_gap": 15,
        "bottom": (0, 980, 1920, 100),
        "hint": (40, 996),
        "mode_watch": (680, 992, 330, 70),    # Mode 1 sign, Mode 2 sign next to it
        "mode_play": (1025, 992, 330, 70),
        "start_now": (1560, 992, 320, 70),
    },
    "sim": {                              # HUD over the map (screen pixels); kept off the rooms
        "controls": (0, 0, 1920, 70),     # top bar
        "speed_buttons": (1500, 7, 90, 56),   # first button, then step right
        "speed_step": 102,
        "stats": (1625, 80, 285, 835),    # right edge of the map is grass
        "gantt": (20, 925, 1590, 145),    # bottom edge of the map is grass
        "center_msg": (960, 540),         # PAUSED / WAVE OVER
        "toast": (960, 430),              # short message for an invalid click (midtop, corridor wall)
        "pause_menu": (330, 440, 500, 400),   # over the reception: no beds there
        "pause_button": (60, 115, 380, 64),   # first button, offset inside the pause menu
        "pause_step": 80,                     # RESUME, SETTINGS, QUIT TO MENU
        "bed_label_gems": 9,              # gem size above each bed
    },
    "results": {
        "title": (960, 14),
        "compare": (40, 92, 1150, 440),   # "Compare all algorithms" table
        "score": (1215, 92, 665, 440),
        "insights": (40, 548, 1840, 150), # plain-language explanations (core/explain.py)
        "gantt_player": (40, 708, 1840, 124),
        "gantt_optimal": (40, 840, 1840, 124),
        "menu": (40, 992, 200, 70),
        "help": (256, 992, 280, 70),      # HOW IT WORKS
        "replay_prev": (556, 992, 56, 70),    # REPLAY WITH <algorithm>, arrows pick it
        "replay": (618, 992, 430, 70),
        "replay_next": (1054, 992, 56, 70),
        "retry": (1180, 992, 340, 70),
        "next": (1560, 992, 300, 70),
    },
    "summary": {
        "title": (960, 36),
        "card": (360, 130, 1200, 270),    # the wave just played
        "table": (210, 430, 1500, 470),   # every wave so far
        "next": (1560, 992, 320, 70),
    },
    "final": {                            # VICTORY
        "title": (960, 30),
        "headline": (960, 112),           # total score / stars / saved
        "table": (210, 232, 1500, 496),
        "verdict": (960, 750),
        "menu": (1200, 992, 320, 70),
        "exit": (1560, 992, 320, 70),
    },
    "help": {                             # HOW IT WORKS
        "title": (960, 20), "subtitle": (960, 92),
        "origin": (40, 140), "card": (600, 410), "gap": (20, 20), "cols": 3,
        "back": (1560, 992, 320, 70),
    },
    "settings": {
        "title": (960, 60), "panel": (430, 190, 1060, 620),
        "row_origin": (490, 250), "row_step": 92, "label_w": 300, "slider": (330, 18, 520, 26),
        "back": (800, 960, 320, 70),
    },
    "game_over": {
        "title": (960, 120),
        "panel": (460, 270, 1000, 520),
        "retry": (1180, 992, 320, 70),
        "menu": (1560, 992, 320, 70),
    },
    # Hospital map, in MAP IMAGE PIXELS (1344x756), not screen pixels: the game
    # scales them to 1920x1080 when drawing. F3 on the SIM screen draws all of this.
    "map": {
        "image_size": (1344, 756),       # coordinate space, NOT the file size (file is 2x this)
        "rooms": {                       # (x, y, w, h)
            "office": (215, 95, 295, 185),
            "ward_middle": (545, 82, 290, 195),         # beds 7-8
            "ward_top_right": (865, 97, 262, 180),      # beds 5-6
            "corridor": (215, 355, 910, 52),
            "reception": (215, 405, 378, 240),          # waiting room = ready queue
            "ward_bottom_right": (775, 405, 352, 240),  # beds 1-4
        },
        # bed: rect = the baked bed on the map; node = waypoint where the doctor
        # stands; face = which way the doctor looks while treating
        "beds": {
            1: {"rect": (830, 465, 43, 70), "node": "bed1", "face": "left"},
            2: {"rect": (1030, 465, 43, 70), "node": "bed2", "face": "right"},
            3: {"rect": (830, 567, 43, 68), "node": "bed3", "face": "left"},
            4: {"rect": (1030, 567, 43, 68), "node": "bed4", "face": "right"},
            5: {"rect": (920, 157, 43, 68), "node": "bed5", "face": "left"},
            6: {"rect": (1030, 157, 43, 68), "node": "bed6", "face": "right"},
            7: {"rect": (605, 137, 43, 70), "node": "bed7", "face": "left"},
            8: {"rect": (740, 137, 43, 70), "node": "bed8", "face": "right"},
        },
        "spawn": "spawn",                # patients walk in from here (stone path, west door)
        "exit": "exit",                  # healed patients leave here
        "desk": "desk",                  # doctor's idle spot in the office
        "waypoints": {                   # name -> (x, y), feet positions
            "desk": (432, 262), "office_hall": (402, 300), "c_office": (402, 382),
            "recep_top": (405, 450), "recep_left": (350, 470), "recep_low": (350, 545),
            "recep_door": (403, 585),
            "spawn": (0, 396), "west_door": (232, 392),     # stone path at the left edge, west door
            "c_mid": (738, 382), "mid_door": (738, 300), "mid_in": (700, 240),
            "bed7": (672, 212), "bed8": (722, 212),
            "c_br": (952, 382), "br_door": (952, 440), "br_mid": (952, 530), "br_low": (952, 632),
            "bed1": (905, 530), "bed3": (905, 632), "bed2": (1000, 530), "bed4": (1000, 632),
            "c_tr": (995, 382), "tr_door": (995, 300), "tr_in": (997, 258),
            "bed5": (975, 228), "bed6": (1015, 228),
            "c_right": (1100, 382), "exit": (1175, 368),
        },
        "links": [                       # walkable connections (both directions)
            ("desk", "office_hall"), ("office_hall", "c_office"),
            ("c_office", "recep_top"), ("recep_top", "recep_left"), ("recep_left", "recep_low"),
            ("recep_low", "recep_door"),
            ("spawn", "west_door"), ("west_door", "c_office"),
            ("c_office", "c_mid"), ("c_mid", "c_br"), ("c_br", "c_tr"), ("c_tr", "c_right"),
            ("c_right", "exit"),
            ("c_mid", "mid_door"), ("mid_door", "mid_in"), ("mid_in", "bed7"), ("mid_in", "bed8"),
            ("c_tr", "tr_door"), ("tr_door", "tr_in"), ("tr_in", "bed5"), ("tr_in", "bed6"),
            ("c_br", "br_door"), ("br_door", "br_mid"), ("br_mid", "br_low"),
            ("br_mid", "bed1"), ("br_mid", "bed2"), ("br_low", "bed3"), ("br_low", "bed4"),
        ],
    },
    "debug": {
        "origin": (40, 90), "cell": (440, 238), "cols": 4,
        "sprite_width": 70, "sprite_step": 100,
        "doctor_origin": (200, 400), "doctor_step": (300, 420), "doctor_cols": 6,
    },
}
