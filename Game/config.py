"""Tunable game values (the 'values still to confirm' table). Time unit = 1 tick."""

WAVE_LENGTH = 40               # ticks per wave
WAVE_SIZE = 8                  # patients per wave

SHORT_BURST = (2, 4)           # inclusive ranges
LONG_BURST = (6, 9)
DEADLINE_RANGE = (5, 20)       # ticks after arrival within which treatment must START
DEADLINE_TIGHTEN_PER_WAVE = 2  # from wave 3 on, the max deadline drops by this per wave
ARRIVAL_RANGE = (0, 25)        # must stay < WAVE_LENGTH
PRIORITY_RANGE = (1, 5)        # 1 = most urgent
