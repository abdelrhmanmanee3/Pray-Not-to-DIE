"""Wave score (all numbers in config.py).

score = 100 * optimal_avg_wait / player_avg_wait, capped at 100
      - DEATH_PENALTY      per death the optimal algorithm avoided
      - STARVATION_PENALTY per starved survivor the optimal algorithm avoided
stars: 90+ = 3, 70+ = 2, 50+ = 1
"""
from dataclasses import dataclass

import config
from core.metrics import WaveMetrics


@dataclass
class Score:
    base: float              # the waiting-time ratio part, 0..100
    death_deduction: float
    starvation_deduction: float
    total: float             # never below 0
    stars: int


def stars_for(score: float) -> int:
    return sum(1 for threshold in config.STAR_THRESHOLDS if score >= threshold)


def wave_score(player: WaveMetrics, optimal: WaveMetrics) -> Score:
    if player.avg_waiting <= 0:
        base = config.SCORE_MAX                     # nobody waited at all: perfect
    else:
        base = min(config.SCORE_MAX, config.SCORE_MAX * optimal.avg_waiting / player.avg_waiting)
    deaths = config.DEATH_PENALTY * max(0, player.deaths - optimal.deaths)
    starved = config.STARVATION_PENALTY * max(0, player.starved - optimal.starved)
    total = max(0.0, base - deaths - starved)
    return Score(round(base, 1), deaths, starved, round(total, 1), stars_for(total))
