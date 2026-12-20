"""Hand-solved cases. Expected values were worked out on paper first.

Example A (wave length 20, all deadlines 20, so nobody dies):
    id  arr  burst  prio
    P1   0     5     3
    P2   1     3     1
    P3   2     1     4
    P4   3     2     2
"""
import unittest

from core import schedulers as S
from core.engine import run_wave
from core.patient import Status
from tests.helpers import P, by_id, pad

WL = 20


def example_a():
    return [P(1, 0, 5, 3), P(2, 1, 3, 1), P(3, 2, 1, 4), P(4, 3, 2, 2)]


class TestExampleA(unittest.TestCase):
    def check(self, scheduler, timeline, start, finish):
        r = run_wave(example_a(), scheduler, WL)
        self.assertEqual(r.timeline, pad(timeline, WL))
        pts = by_id(r)
        self.assertEqual({i: p.start_time for i, p in pts.items()}, start)
        self.assertEqual({i: p.finish_time for i, p in pts.items()}, finish)
        self.assertEqual((r.survivors, r.deaths), (4, 0))

    def test_fcfs(self):
        # P1 0-5, P2 5-8, P3 8-9, P4 9-11
        # TAT 5,7,7,8   WT 0,4,6,6   RT 0,4,6,6
        self.check(S.FCFS(), [1] * 5 + [2] * 3 + [3] + [4] * 2,
                   start={1: 0, 2: 5, 3: 8, 4: 9}, finish={1: 5, 2: 8, 3: 9, 4: 11})

    def test_sjf(self):
        # P1 0-5, then shortest first: P3 5-6, P4 6-8, P2 8-11
        # TAT 5,10,4,5   WT 0,7,3,3   RT 0,7,3,3
        self.check(S.SJF(), [1] * 5 + [3] + [4] * 2 + [2] * 3,
                   start={1: 0, 2: 8, 3: 5, 4: 6}, finish={1: 5, 2: 11, 3: 6, 4: 8})

    def test_srtf(self):
        # t0 P1; t1 P2(3)<P1(4) preempts; t2 P3(1)<P2(2) preempts, ends at 3;
        # t3 P2(2) vs P4(2) tie -> earlier arrival P2, ends at 5; P4 5-7; P1 resumes 7-11
        # TAT 11,4,1,4   WT 6,1,0,2   RT 0,0,0,2
        self.check(S.SRTF(), [1, 2, 3, 2, 2, 4, 4, 1, 1, 1, 1],
                   start={1: 0, 2: 1, 3: 2, 4: 5}, finish={1: 11, 2: 5, 3: 3, 4: 7})

    def test_priority(self):
        # P1 0-5, then by priority: P2(1) 5-8, P4(2) 8-10, P3(4) 10-11
        # TAT 5,7,9,7   WT 0,4,8,5   RT 0,4,8,5
        self.check(S.Priority(), [1] * 5 + [2] * 3 + [4] * 2 + [3],
                   start={1: 0, 2: 5, 3: 10, 4: 8}, finish={1: 5, 2: 8, 3: 11, 4: 10})

    def test_preemptive_priority(self):
        # t0 P1; t1 P2(prio1) preempts, runs 1-4; t4 P4(2) beats P1(3), runs 4-6;
        # P1 resumes 6-10; P3(4) last at 10-11
        # TAT 10,3,9,3   WT 5,0,8,1   RT 0,0,8,1
        self.check(S.PreemptivePriority(), [1, 2, 2, 2, 4, 4, 1, 1, 1, 1, 3],
                   start={1: 0, 2: 1, 3: 10, 4: 4}, finish={1: 10, 2: 4, 3: 11, 4: 6})


class TestDeadlines(unittest.TestCase):
    def test_dead_exactly_at_deadline_moment(self):
        # FCFS: P1 occupies 0-6. P2 arrives 1 with deadline 5 -> dead at t=6,
        # even though the doctor frees up at exactly t=6.
        r = run_wave([P(1, 0, 6), P(2, 1, 2, deadline=5), P(3, 2, 2)], S.FCFS(), WL)
        p = by_id(r)
        self.assertEqual(p[2].status, Status.DEAD)
        self.assertEqual(p[2].death_time, 6)
        self.assertIsNone(p[2].start_time)
        self.assertEqual((p[1].finish_time, p[3].start_time, p[3].finish_time), (6, 6, 8))
        self.assertEqual(r.timeline, pad([1] * 6 + [3] * 2, WL))
        self.assertEqual((r.survivors, r.deaths), (2, 1))

    def test_starting_one_tick_before_deadline_survives(self):
        # same as above but deadline 6 -> must start before t=7; starts at t=6
        r = run_wave([P(1, 0, 6), P(2, 1, 2, deadline=6)], S.FCFS(), WL)
        p2 = by_id(r)[2]
        self.assertEqual((p2.status, p2.start_time, p2.finish_time), (Status.HEALED, 6, 8))

    def test_started_patient_is_immune_when_interrupted(self):
        # SRTF. P1 has deadline 5 but starts at t=0, is interrupted until t=5.
        # P1 t0 | P2 t1-2 | P3 t3-4 | P1 resumes t5-7 (deadline time 5 no longer applies)
        r = run_wave([P(1, 0, 4, deadline=5), P(2, 1, 2), P(3, 3, 2)], S.SRTF(), WL)
        p = by_id(r)
        self.assertEqual(r.timeline, pad([1, 2, 2, 3, 3, 1, 1, 1], WL))
        self.assertEqual((p[1].status, p[1].start_time, p[1].finish_time), (Status.HEALED, 0, 8))


class TestWaveEnd(unittest.TestCase):
    def test_unfinished_and_never_started_both_die_at_wave_end(self):
        # wave length 6, FCFS: P1 0-4 done; P2 starts 4, only 2 of 4 treated -> DEAD at 6
        # (start_time kept); P3 never started -> DEAD at 6
        r = run_wave([P(1, 0, 4), P(2, 1, 4), P(3, 2, 1)], S.FCFS(), 6)
        p = by_id(r)
        self.assertEqual(p[1].status, Status.HEALED)
        self.assertEqual((p[2].status, p[2].death_time, p[2].treated, p[2].start_time), (Status.DEAD, 6, 2, 4))
        self.assertEqual((p[3].status, p[3].death_time, p[3].start_time), (Status.DEAD, 6, None))
        self.assertEqual((r.survivors, r.deaths), (1, 2))
        self.assertEqual(r.timeline, [1, 1, 1, 1, 2, 2])

    def test_deadline_beyond_wave_is_capped_at_wave_end(self):
        r = run_wave([P(1, 0, 8), P(2, 1, 1, deadline=20)], S.FCFS(), 6)
        self.assertEqual((by_id(r)[2].status, by_id(r)[2].death_time), (Status.DEAD, 6))


class TestEdgeCases(unittest.TestCase):
    def test_idle_before_first_arrival(self):
        r = run_wave([P(1, 3, 2)], S.FCFS(), 10)
        self.assertEqual(r.timeline, pad([None] * 3 + [1, 1], 10))
        self.assertEqual(by_id(r)[1].start_time, 3)

    def test_same_arrival_same_burst_lower_id_first(self):
        r = run_wave([P(1, 0, 2), P(2, 1, 3), P(3, 1, 3)], S.SJF(), WL)
        self.assertEqual(r.timeline, pad([1, 1, 2, 2, 2, 3, 3, 3], WL))

    def test_equal_priority_arrival_does_not_preempt(self):
        r = run_wave([P(1, 0, 4, 2), P(2, 1, 1, 2)], S.PreemptivePriority(), WL)
        self.assertEqual(r.timeline, pad([1, 1, 1, 1, 2], WL))

    def test_non_preemptive_ignores_better_arrival(self):
        r = run_wave([P(1, 0, 4, 5), P(2, 1, 1, 1)], S.Priority(), WL)
        self.assertEqual(r.timeline, pad([1, 1, 1, 1, 2], WL))

    def test_inputs_not_modified_and_rerunnable(self):
        pts = example_a()
        a = run_wave(pts, S.SRTF(), WL)
        b = run_wave(pts, S.SRTF(), WL)
        self.assertEqual(a.timeline, b.timeline)
        self.assertTrue(all(p.remaining == p.burst and p.start_time is None for p in pts))

    def test_events_include_preempt(self):
        r = run_wave([P(1, 0, 5), P(2, 1, 1)], S.SRTF(), WL)
        kinds = [(e.t, e.kind, e.patient_id) for e in r.events]
        self.assertIn((1, "preempt", 1), kinds)
        self.assertIn((2, "finish", 2), kinds)

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            run_wave([P(1, 0, 2), P(1, 1, 2)], S.FCFS(), WL)     # duplicate ids
        with self.assertRaises(ValueError):
            run_wave([P(1, 20, 2)], S.FCFS(), WL)                # arrives after wave end


if __name__ == "__main__":
    unittest.main()
