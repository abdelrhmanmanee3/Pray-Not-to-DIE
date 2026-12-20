"""Each explanation template against a tiny scenario that can be solved by hand.
No walking (travel=None) unless a test says so, so the timelines are textbook ones."""
import dataclasses

import config
from core import schedulers as S
from core.comparator import compare
from core.engine import run_wave
from core.explain import Insight, better_algorithm, convoy, explain, pick, starvation, switching
from core.metrics import compute
from core.patient import Patient


def P(pid, at, bt, pr=3, deadline=40):
    return Patient(pid, at, bt, pr, deadline)


# Convoy: P1 needs 8 ticks and arrives first; P2 and P3 need 1 tick each.
CONVOY = [P(1, 0, 8), P(2, 1, 1), P(3, 1, 1)]


def test_convoy_effect_sentence():
    # FCFS: P1 0-7, P2 at 8, P3 at 9.  P2 waits 8-1 = 7, P3 waits 9-1 = 8.
    # Ticks spent behind a LONGER patient: P2 7 (P1), P3 7 (P1; P2 is not longer) -> tie, P3 waited more.
    m = compute(run_wave(CONVOY, S.FCFS(), 20))
    i = convoy(m)
    assert i.text == "Patient 3 waited 8 ticks because the doctor treated longer patients first (convoy effect)."
    assert i.impact == 7


def test_no_convoy_when_short_patients_go_first():
    # SRTF: P1 0, P2 1, P3 2, P1 3-9 -> the short ones never wait behind P1
    assert convoy(compute(run_wave(CONVOY, S.SRTF(), 20))) is None


def test_better_algorithm_sentence_mode1_and_mode2():
    # FCFS waits: P1 0, P2 7, P3 8 -> 5.0.  SRTF: P1 finishes at 10 (10-0-8 = 2), P2 0, P3 1 -> 1.0.
    c = compare(CONVOY, 20)
    fcfs = c.results["FCFS"]
    assert (fcfs.avg_waiting, c.results["SRTF"].avg_waiting) == (5.0, 1.0)
    i = better_algorithm(fcfs, c, mode_play=False)
    assert i.text == "SRTF would have cut the average waiting time by 4.0 ticks compared with FCFS."
    assert i.impact == 12                                  # 4.0 ticks saved x 3 patients
    you = dataclasses.replace(fcfs, algorithm="You")
    assert better_algorithm(you, c, mode_play=True).text == "SRTF would have cut your average waiting time by 4.0 ticks."
    assert better_algorithm(c.results["SRTF"], c, mode_play=False) is None    # nobody beats the best


# Starvation: P2 is the only low-priority patient (PR 5); urgent patients keep arriving after it.
STARVE = [P(1, 0, 4, 1), P(2, 1, 1, 5), P(3, 3, 4, 1), P(4, 7, 4, 1), P(5, 11, 4, 2)]


def test_starvation_sentence():
    # Priority (non-preemptive): P1 0-3, P3 4-7, P4 8-11, P5 12-15, P2 16.
    # P2 waits 16 - 1 = 15 > 12; P3, P4, P5 came later, are more urgent and started first -> 3.
    m = compute(run_wave(STARVE, S.Priority(), 30))
    i = starvation(m, "Priority scheduling")
    assert i.text == ("Priority scheduling left Patient 2 waiting 15 ticks while 3 more urgent patients "
                      "who came later went first (starvation).")
    assert i.impact == 15
    assert starvation(compute(run_wave(STARVE, S.FCFS(), 30)), "FCFS scheduling") is None   # FCFS: P2 goes 2nd


def test_switching_sentence_only_when_walking_more_than_optimal():
    m = compute(run_wave(CONVOY, S.FCFS(), 20))
    player = dataclasses.replace(m, switches=5, switch_ticks=9)
    optimal = dataclasses.replace(m, switches=3, switch_ticks=5)
    i = switching(player, optimal, mode_play=True)
    assert i.text == "You switched patients 5 times; each switch cost 1.8 ticks of walking."      # 9 / 5
    assert i.impact == 4                                                                         # 9 - 5
    assert switching(optimal, optimal, mode_play=True) is None


def test_at_most_three_insights_biggest_impact_first():
    found = pick([Insight("a", 2, "a"), None, Insight("b", 9, "b"), Insight("c", 5, "c"), Insight("d", 7, "d")])
    assert [i.kind for i in found] == ["b", "d", "c"]
    assert len(found) == config.EXPLAIN_MAX == 3


def test_explain_on_the_convoy_wave():
    c = compare(CONVOY, 20)
    insights = explain(c.results["FCFS"], c, c.optimal(False), mode_play=False)
    assert [i.kind for i in insights] == ["better_algorithm", "convoy"]      # 12 then 7; no starvation, no walking
