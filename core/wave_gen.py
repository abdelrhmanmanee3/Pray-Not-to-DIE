import random
from typing import List, Optional

import config
from core.patient import Patient


def wave_spec(wave_number: int) -> dict:
    return config.WAVES[wave_number - 1]


def generate_wave(wave_number: int, seed: Optional[int] = None,
                  size: int = config.WAVE_SIZE) -> List[Patient]:
    """Build wave `wave_number` from its row in config.WAVES (see the comment there).

    Patients are numbered 1..size in order of arrival, so the 'lower patient
    number' tie-break is consistent with arrival order. Patient 1 always arrives at t=0.
    Same seed -> same wave, so a wave can be retried.
    """
    spec = wave_spec(wave_number)
    rng = random.Random(seed)
    kind, first, last = spec["arrivals"]
    n = size - len(spec["special"])
    if kind == "spread":                       # evenly spaced, +-1 tick of jitter
        step = (last - first) / max(1, n - 1)
        arrivals = [min(last, max(first, round(first + i * step) + rng.randint(-1, 1))) for i in range(n)]
    else:                                      # "random": anywhere in the range
        arrivals = [rng.randint(first, last) for _ in range(n)]
    raw = [(a, rng.randint(*spec["bursts"]), rng.choice(spec["priorities"]), rng.randint(*spec["deadline"]))
           for a in arrivals]
    for f in spec["special"]:                  # the patients that make the wave's lesson
        raw.append((f["arrival"], f["burst"], f["priority"], f.get("deadline", rng.randint(*spec["deadline"]))))
    raw.sort(key=lambda r: r[0])               # stable: equal arrivals keep generation order
    raw[0] = (0,) + raw[0][1:]                 # the earliest patient always arrives at t=0
    return [Patient(i + 1, a, b, pr, d) for i, (a, b, pr, d) in enumerate(raw)]


# Hand-checkable teaching example (the "Wave 3" set from the course), given as (AT, BT, PR), PR 1 = most urgent.
WAVE3_EXAMPLE = [(0, 4, 1), (1, 3, 5), (2, 6, 1), (3, 2, 4), (4, 5, 3), (5, 3, 2), (6, 7, 1), (7, 4, 3)]


def example_wave(deadline: int = config.WAVE_LENGTH) -> List[Patient]:
    """WAVE3_EXAMPLE as patients. The deadline is long enough that nobody dies."""
    return [Patient(i + 1, at, bt, pr, deadline) for i, (at, bt, pr) in enumerate(WAVE3_EXAMPLE)]
