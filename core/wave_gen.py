import random
from typing import List, Optional

import config
from core.patient import Patient


def generate_wave(wave_number: int, seed: Optional[int] = None,
                  size: int = config.WAVE_SIZE) -> List[Patient]:
    """Wave 1: short treatments. Wave 2: long. Wave 3+: mixed, with tighter deadlines.

    Patients are numbered 1..size in order of arrival, so the 'lower patient
    number' tie-break is consistent with arrival order. Patient 1 always arrives at t=0.
    Same seed -> same wave.
    """
    rng = random.Random(seed)
    d_lo, d_hi = config.DEADLINE_RANGE
    if wave_number >= 3:
        d_hi = max(d_lo, d_hi - config.DEADLINE_TIGHTEN_PER_WAVE * (wave_number - 2))

    raw = []
    for _ in range(size):
        if wave_number == 1:
            burst_range = config.SHORT_BURST
        elif wave_number == 2:
            burst_range = config.LONG_BURST
        else:
            burst_range = rng.choice([config.SHORT_BURST, config.LONG_BURST])
        raw.append((
            rng.randint(*config.ARRIVAL_RANGE),
            rng.randint(*burst_range),
            rng.randint(*config.PRIORITY_RANGE),
            rng.randint(d_lo, d_hi),
        ))
    raw.sort(key=lambda r: r[0])  # stable: equal arrivals keep generation order
    raw[0] = (0,) + raw[0][1:]    # the earliest patient always arrives at t=0 (start of the Gantt chart)
    return [Patient(i + 1, a, b, pr, d) for i, (a, b, pr, d) in enumerate(raw)]


# Hand-checkable teaching example (the "Wave 3/10" set), given as (AT, BT, PR), PR 1 = most urgent.
WAVE3_EXAMPLE = [(0, 4, 1), (1, 3, 5), (2, 6, 1), (3, 2, 4), (4, 5, 3), (5, 3, 2), (6, 7, 1), (7, 4, 3)]


def example_wave(deadline: int = config.WAVE_LENGTH) -> List[Patient]:
    """WAVE3_EXAMPLE as patients. The deadline is long enough that nobody dies."""
    return [Patient(i + 1, at, bt, pr, deadline) for i, (at, bt, pr) in enumerate(WAVE3_EXAMPLE)]
