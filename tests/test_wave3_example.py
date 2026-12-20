"""The Wave 3 example, solved by hand. (AT, BT, PR), PR 1 = most urgent, 5 = least:
    P1 (0,4,1) P2 (1,3,5) P3 (2,6,1) P4 (3,2,4) P5 (4,5,3) P6 (5,3,2) P7 (6,7,1) P8 (7,4,3)
Total burst 34, so everyone finishes by t=34 inside the 40-tick wave.

FCFS       1:0-4 2:4-7 3:7-13 4:13-15 5:15-20 6:20-23 7:23-30 8:30-34
           WT 0,3,5,10,11,15,17,23 = 84 -> 10.5    TAT 118 -> 14.75   RT = WT -> 10.5
SJF        1:0-4 4:4-6 2:6-9 (tie with P6 on BT 3, P2 arrived first) 6:9-12 8:12-16 5:16-21 3:21-27 7:27-34
           WT 0,5,19,1,12,4,21,5 = 67 -> 8.375     TAT 101 -> 12.625  RT -> 8.375
SRTF       same as SJF here: no arrival is ever shorter than what is left of the running patient
           (t1: P2 needs 3, P1 has 3 left -> tie, P1 arrived first and keeps the doctor)
Priority   1:0-4 3:4-10 7:10-17 6:17-20 5:20-25 (tie with P8 on PR 3, P5 arrived first) 8:25-29 4:29-31 2:31-34
           WT 0,30,2,26,16,12,4,18 = 108 -> 13.5   TAT 142 -> 17.75   RT -> 13.5
Prio (P)   same as Priority: no arrival is ever more urgent than the running patient
           (P3 and P7 have PR 1 like the running P1/P3, and a tie does not interrupt)
"""
import pytest

from core import schedulers as S
from core.comparator import compare
from core.engine import run_wave
from core.metrics import compute
from core.wave_gen import example_wave


def blocks(*pairs):
    out = []
    for pid, n in pairs:
        out += [pid] * n
    return out + [None] * (40 - len(out))


EXPECTED = {
    "FCFS": (blocks((1, 4), (2, 3), (3, 6), (4, 2), (5, 5), (6, 3), (7, 7), (8, 4)),
             [0, 3, 5, 10, 11, 15, 17, 23], 10.5, 14.75, 10.5),
    "SJF": (blocks((1, 4), (4, 2), (2, 3), (6, 3), (8, 4), (5, 5), (3, 6), (7, 7)),
            [0, 5, 19, 1, 12, 4, 21, 5], 8.375, 12.625, 8.375),
    "SRTF": (blocks((1, 4), (4, 2), (2, 3), (6, 3), (8, 4), (5, 5), (3, 6), (7, 7)),
             [0, 5, 19, 1, 12, 4, 21, 5], 8.375, 12.625, 8.375),
    "Priority": (blocks((1, 4), (3, 6), (7, 7), (6, 3), (5, 5), (8, 4), (4, 2), (2, 3)),
                 [0, 30, 2, 26, 16, 12, 4, 18], 13.5, 17.75, 13.5),
    "Preemptive Priority": (blocks((1, 4), (3, 6), (7, 7), (6, 3), (5, 5), (8, 4), (4, 2), (2, 3)),
                            [0, 30, 2, 26, 16, 12, 4, 18], 13.5, 17.75, 13.5),
}


@pytest.mark.parametrize("scheduler", S.all_schedulers(), ids=lambda s: s.name)
def test_wave3_by_hand(scheduler):
    timeline, waits, avg_w, avg_t, avg_r = EXPECTED[scheduler.name]
    r = run_wave(example_wave(), scheduler, 40)
    m = compute(r)
    assert r.timeline == timeline
    assert [p.waiting for p in m.patients] == waits
    assert (m.avg_waiting, m.avg_turnaround, m.avg_response) == (avg_w, avg_t, avg_r)
    assert m.deaths == 0


def test_wave3_comparator():
    c = compare(example_wave(), 40)
    assert list(c.results) == ["FCFS", "SJF", "SRTF", "Priority", "Preemptive Priority"]
    assert c.optimal(preemptive=False).algorithm == "SJF"
    assert c.optimal(preemptive=True).algorithm == "SRTF"
    # SJF and SRTF tie on every measure; the tie goes to the earlier one in the list
    assert c.most_efficient().algorithm == "SJF"
    assert [m.algorithm for m in c.ranking()] == ["SJF", "SRTF", "FCFS", "Priority", "Preemptive Priority"]
