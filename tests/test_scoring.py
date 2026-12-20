"""Scoring, with cases small enough to check by hand.
Penalties used (config.py): death 10, starvation 5, ignored critical 5."""
import config
from core import schedulers as S
from core.comparator import compare
from core.engine import run_wave
from core.metrics import WaveMetrics, compute
from core.patient import Patient
from core.scoring import base_score, stars_for, wave_score
from core.wave_gen import example_wave


def M(avg_wait, deaths=0, starved=0, critical=0):
    """A WaveMetrics with only the numbers the score reads."""
    return WaveMetrics("X", [], avg_wait, 0.0, 0.0, deaths, starved, [], [], 0, critical)


def test_penalties_used_by_these_tests():
    assert (config.DEATH_PENALTY, config.STARVATION_PENALTY, config.CRITICAL_PENALTY) == (10, 5, 5)


def test_base_formula():
    assert base_score(8, 4) == 50              # 100 * 4 / 8
    s = wave_score(M(8), M(4))
    assert (s.base, s.total, s.stars) == (50, 50, 1)


def test_base_is_capped_at_100():
    assert base_score(4, 6) == 100             # 150 -> capped (player beat "optimal", e.g. fewer deaths)


def test_zero_player_wait_gives_100_without_dividing_by_zero():
    assert base_score(0, 0) == 100
    assert base_score(0, 3) == 100
    assert wave_score(M(0), M(0)).total == 100


def test_each_deduction_is_its_own_line_and_counts_only_beyond_optimal():
    player = M(5, deaths=3, starved=2, critical=1)
    optimal = M(5, deaths=1, starved=0, critical=0)
    s = wave_score(player, optimal)
    lines = [(d.label, d.count, d.points) for d in s.deductions]
    assert lines == [("Deaths", 2, 20), ("Starvation", 2, 10), ("Ignored critical", 1, 5)]
    assert (s.base, s.total, s.stars) == (100, 65, 1)          # 100 - 20 - 10 - 5


def test_doing_better_than_optimal_never_adds_points():
    s = wave_score(M(5, deaths=1), M(5, deaths=2))
    assert s.deduction("Deaths") == 0 and s.total == 100


def test_score_never_goes_below_zero():
    s = wave_score(M(8, deaths=8), M(4))                     # 50 - 80
    assert (s.total, s.stars) == (0, 0)


def test_star_thresholds():
    assert [stars_for(x) for x in (100, 90, 89.9, 70, 69.9, 50, 49.9, 0)] == [3, 3, 2, 2, 1, 1, 0, 0]


def test_ignored_critical_on_a_tiny_wave():
    # P1 (priority 5, burst 3) arrives first; P2 is critical (priority 1) and arrives at t=1.
    pts = [Patient(1, 0, 3, 5, 30), Patient(2, 1, 1, 1, 30)]
    fcfs = compute(run_wave(pts, S.FCFS(), 10))                 # P2 waits during t=1,2 -> ignored
    prio = compute(run_wave(pts, S.PreemptivePriority(), 10))   # P2 interrupts P1 at t=1 -> not ignored
    assert (fcfs.ignored_critical, prio.ignored_critical) == (1, 0)


def test_wave3_example_by_hand():
    # Critical patients are P1, P3, P7 (PR 1).
    # FCFS treats P2 (PR 5) during 4-7 while P3 waits and P7 arrives at 6 -> 2 ignored.
    # SJF treats P4 (4-6) while P3 waits, then P2 (6-9) while P3 and P7 wait -> 2 ignored.
    # Priority treats P1, P3, P7 first -> 0 ignored.
    c = compare(example_wave(), 40)
    counts = {name: m.ignored_critical for name, m in c.results.items()}
    assert (counts["FCFS"], counts["SJF"], counts["Priority"]) == (2, 2, 0)
    fcfs = wave_score(c.results["FCFS"], c.optimal(False))
    assert fcfs.base == 79.8                                    # 100 * 8.375 / 10.5 = 79.76
    # FCFS starves 3 survivors (waits 15, 17, 23 > 12), SJF 2 (19, 21): one extra -> -5.
    # Ignored critical: 2 vs 2 -> no deduction.
    assert [d.points for d in fcfs.deductions] == [0, 5, 0]
    assert (fcfs.total, fcfs.stars) == (74.8, 2)
    best = wave_score(c.results["SJF"], c.optimal(False))
    assert (best.total, best.stars) == (100, 3)
