"""Wave score (pure logic, all numbers in config.py).

base  = 100 * optimal_avg_wait / player_avg_wait, capped at 100
        (player avg wait of 0 -> 100: nobody waited, nothing to improve)
total = base - deductions, never below SCORE_FLOOR
Deductions, each counted only BEYOND what the optimal run had (user decision):
  DEATH_PENALTY       per dead patient
  STARVATION_PENALTY  per survivor who waited longer than STARVATION_LIMIT
  CRITICAL_PENALTY    per critical patient left waiting while a less urgent one was treated
stars: 90+ = 3, 70+ = 2, 50+ = 1, else 0
"""
from dataclasses import dataclass
from typing import List

import config
from core.metrics import WaveMetrics


@dataclass
class Deduction:
    label: str
    count: int               # how many beyond the optimal run
    points: float            # count * penalty


@dataclass
class Score:
    base: float              # the waiting-time ratio part, 0..100
    deductions: List[Deduction]
    total: float             # never below config.SCORE_FLOOR
    stars: int

    def deduction(self, label: str) -> float:
        return next(d.points for d in self.deductions if d.label == label)


def stars_for(score: float) -> int:
    return sum(1 for threshold in config.STAR_THRESHOLDS if score >= threshold)


def base_score(player_avg_wait: float, optimal_avg_wait: float) -> float:
    if player_avg_wait <= 0:
        return config.SCORE_MAX                 # nobody waited at all: perfect (no division by zero)
    return min(config.SCORE_MAX, config.SCORE_MAX * optimal_avg_wait / player_avg_wait)


def wave_score(player: WaveMetrics, optimal: WaveMetrics) -> Score:
    base = base_score(player.avg_waiting, optimal.avg_waiting)
    rules = [("Deaths", player.deaths, optimal.deaths, config.DEATH_PENALTY),
             ("Starvation", player.starved, optimal.starved, config.STARVATION_PENALTY),
             ("Ignored critical", player.ignored_critical, optimal.ignored_critical, config.CRITICAL_PENALTY)]
    deductions = []
    for label, mine, best, penalty in rules:
        extra = max(0, mine - best)
        deductions.append(Deduction(label, extra, extra * penalty))
    total = max(config.SCORE_FLOOR, base - sum(d.points for d in deductions))
    return Score(round(base, 1), deductions, round(total, 1), stars_for(total))
