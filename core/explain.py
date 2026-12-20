"""Plain-language explanations after a wave (pure logic, no pygame).

Every sentence is built from the wave's real numbers. Each insight has an
`impact` measured in ticks of waiting (or walking) it is about, and only the
config.EXPLAIN_MAX biggest are shown.

Templates:
  better_algorithm  another algorithm would have lowered the average waiting time
  convoy            a short patient waited behind longer ones (convoy effect)
  starvation        later, more urgent patients kept going first (starvation)
  switching         the doctor walked more than in the optimal run (context switches)
"""
from dataclasses import dataclass
from typing import List, Optional

import config
from core.comparator import Comparison
from core.metrics import WaveMetrics


@dataclass
class Insight:
    kind: str
    impact: float
    text: str


def unit() -> str:
    return config.TIME_UNIT


def better_algorithm(player: WaveMetrics, comparison: Comparison, mode_play: bool) -> Optional[Insight]:
    """The algorithm with the lowest average waiting time, if it beats the player's run."""
    others = [m for name, m in comparison.results.items() if mode_play or name != player.algorithm]
    best = min(others, key=lambda m: m.avg_waiting)
    gain = player.avg_waiting - best.avg_waiting
    if gain < config.EXPLAIN_MIN_GAIN:
        return None
    if mode_play:
        text = f"{best.algorithm} would have cut your average waiting time by {gain:.1f} {unit()}."
    else:
        text = (f"{best.algorithm} would have cut the average waiting time by {gain:.1f} {unit()} "
                f"compared with {player.algorithm}.")
    return Insight("better_algorithm", gain * len(player.patients), text)


def convoy(run: WaveMetrics) -> Optional[Insight]:
    """Convoy effect: the patient who spent the most ticks waiting while the doctor
    treated patients with LONGER treatments than theirs."""
    burst = {p.id: p.burst for p in run.patients}
    best = None
    for p in run.patients:
        blocked = sum(1 for t in range(p.arrival, min(p.end, len(run.timeline)))
                      if isinstance(run.timeline[t], int) and run.timeline[t] != p.id
                      and burst[run.timeline[t]] > p.burst)
        if blocked >= config.CONVOY_MIN_TICKS and 2 * blocked >= p.waiting:
            if best is None or (blocked, p.waiting) > (best[0], best[1].waiting):
                best = (blocked, p)
    if best is None:
        return None
    blocked, p = best
    return Insight("convoy", blocked, f"Patient {p.id} waited {p.waiting} {unit()} because the doctor treated "
                                      f"longer patients first (convoy effect).")


def starvation(run: WaveMetrics, subject: str) -> Optional[Insight]:
    """Starvation: a patient waited longer than STARVATION_LIMIT while patients who
    came LATER but were MORE urgent kept being treated first."""
    best = None
    for p in run.patients:
        if p.waiting <= config.STARVATION_LIMIT:
            continue
        own_start = p.start if p.start is not None else p.end
        overtakers = [q for q in run.patients if q.arrival > p.arrival and q.priority < p.priority
                      and q.start is not None and q.start < own_start]
        if len(overtakers) >= config.STARVATION_MIN_OVERTAKERS:
            if best is None or p.waiting > best[0].waiting:
                best = (p, len(overtakers))
    if best is None:
        return None
    p, n = best
    return Insight("starvation", p.waiting, f"{subject} left Patient {p.id} waiting {p.waiting} {unit()} while "
                                            f"{n} more urgent patients who came later went first (starvation).")


def switching(player: WaveMetrics, optimal: WaveMetrics, mode_play: bool) -> Optional[Insight]:
    """Context switches: only worth saying when the doctor walked more than in the optimal run."""
    extra = player.switch_ticks - optimal.switch_ticks
    if player.switches == 0 or extra <= 0:
        return None
    who = "You" if mode_play else "The doctor"
    each = player.switch_ticks / player.switches
    return Insight("switching", extra, f"{who} switched patients {player.switches} times; each switch cost "
                                       f"{each:.1f} {unit()} of walking.")


def pick(insights: List[Optional[Insight]], limit: int = config.EXPLAIN_MAX) -> List[Insight]:
    """The `limit` insights with the biggest impact (ties keep template order)."""
    found = [i for i in insights if i is not None]
    return sorted(found, key=lambda i: -i.impact)[:limit]


def explain(player: WaveMetrics, comparison: Comparison, optimal: WaveMetrics, mode_play: bool) -> List[Insight]:
    """At most EXPLAIN_MAX sentences about this wave, biggest impact first."""
    runs = [("You" if mode_play else f"{player.algorithm} scheduling", player)]
    for name in ("Priority", "Preemptive Priority"):     # the algorithms that can starve someone
        if mode_play or name != player.algorithm:
            runs.append((f"{name} scheduling", comparison.results[name]))
    starving = pick([starvation(run, subject) for subject, run in runs], 1)
    return pick([better_algorithm(player, comparison, mode_play), convoy(player),
                 starving[0] if starving else None, switching(player, optimal, mode_play)])
