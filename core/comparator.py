"""Comparator: runs the SAME patients through every algorithm and returns the
results side by side, plus which algorithm is optimal and which is most efficient.

Optimal for average waiting time (what the score compares against):
  - non-preemptive runs: SJF  (shortest job first)
  - preemptive runs:     SRTF (shortest remaining time first)
"""
from dataclasses import dataclass
from typing import Dict, List

import config
from core.engine import run_wave
from core.metrics import WaveMetrics, compute
from core.patient import Patient
from core.schedulers import all_schedulers


@dataclass
class Comparison:
    results: Dict[str, WaveMetrics]      # algorithm name -> metrics, in all_schedulers() order

    def optimal(self, preemptive: bool) -> WaveMetrics:
        name = config.OPTIMAL_PREEMPTIVE if preemptive else config.OPTIMAL_NON_PREEMPTIVE
        return self.results[name]

    def ranking(self) -> List[WaveMetrics]:
        return rank(list(self.results.values()))

    def most_efficient(self) -> WaveMetrics:
        return self.ranking()[0]


def efficiency_key(m) -> tuple:
    """Lower is better: compared in config.EFFICIENCY_ORDER (wait, turnaround, deaths)."""
    return tuple(round(getattr(m, field), 6) for field in config.EFFICIENCY_ORDER)


def rank(items: list) -> list:
    """Sort by efficiency; Python's sort is stable, so ties keep the input order."""
    return sorted(items, key=efficiency_key)


COMPARE_COLUMNS = ["avg_waiting", "avg_turnaround", "avg_response", "switches", "deaths"]


@dataclass
class CompareRow:
    label: str
    metrics: WaveMetrics
    is_player: bool
    is_optimal: bool


def compare_table(comparison: Comparison, player: WaveMetrics, mode_play: bool, preemptive: bool):
    """Rows for the "Compare all algorithms" table: the five algorithms on the same
    patients, plus the player's own run in Mode 2 (in Mode 1 the player's row IS
    one of the algorithms). Also returns, per column, the best (lowest) value."""
    optimal = comparison.optimal(preemptive).algorithm
    rows = [CompareRow(name, m, not mode_play and name == player.algorithm, name == optimal)
            for name, m in comparison.results.items()]
    if mode_play:
        rows.append(CompareRow("You", player, True, False))
    best = {col: min(round(getattr(r.metrics, col), 6) for r in rows) for col in COMPARE_COLUMNS}
    return rows, best


def example_charts(example, wave_length: int = 12) -> Dict[str, list]:
    """Timelines of a tiny (arrival, treatment, priority) example under every
    algorithm, without walking: the mini Gantt charts of the cheat sheet."""
    patients = [Patient(i + 1, a, b, pr, wave_length) for i, (a, b, pr) in enumerate(example)]
    return {s.name: run_wave(patients, s, wave_length).timeline for s in all_schedulers()}


def compare(patients: List[Patient], wave_length: int = config.WAVE_LENGTH, travel=None) -> Comparison:
    """travel: the same walking costs the player had, so the comparison is fair."""
    return Comparison({s.name: compute(run_wave(patients, s, wave_length, travel=travel))
                       for s in all_schedulers()})
