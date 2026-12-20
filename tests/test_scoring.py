import dataclasses

from core.comparator import compare
from core.scoring import stars_for, wave_score
from core.wave_gen import example_wave


def test_score_ratio_and_stars():
    c = compare(example_wave(), 40)
    fcfs = wave_score(c.results["FCFS"], c.optimal(False))
    assert fcfs.base == 79.8                     # 100 * 8.375 / 10.5 = 79.76
    # FCFS starves 3 survivors (waits 15, 17, 23 > 12), SJF starves 2 (19, 21): one extra = -5
    assert (fcfs.starvation_deduction, fcfs.total, fcfs.stars) == (5, 74.8, 2)
    best = wave_score(c.results["SJF"], c.optimal(False))
    assert (best.total, best.stars) == (100, 3)


def test_only_avoidable_deaths_and_starvation_cost_points():
    c = compare(example_wave(), 40)
    opt = dataclasses.replace(c.optimal(False), deaths=1, starved=0)
    player = dataclasses.replace(c.results["SJF"], deaths=3, starved=2)
    s = wave_score(player, opt)
    assert (s.base, s.death_deduction, s.starvation_deduction, s.total) == (100, 20, 10, 70)
    assert s.stars == 2


def test_star_thresholds_and_floor():
    assert [stars_for(x) for x in (100, 90, 89.9, 70, 50, 49.9, 0)] == [3, 3, 2, 2, 1, 0, 0]
    c = compare(example_wave(), 40)
    awful = dataclasses.replace(c.results["FCFS"], deaths=8)
    assert wave_score(awful, c.optimal(False)).total == 0
