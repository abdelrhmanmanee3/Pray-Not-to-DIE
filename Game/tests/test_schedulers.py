import unittest

from core.schedulers import FCFS, SJF, SRTF, Priority, PreemptivePriority
from tests.helpers import P


class TestKeys(unittest.TestCase):
    def test_fcfs_orders_by_arrival_then_id(self):
        a, b, c = P(2, 0, 5), P(1, 1, 1), P(3, 0, 1)
        self.assertEqual([p.id for p in sorted([a, b, c], key=FCFS().key)], [2, 3, 1])

    def test_sjf_tie_on_burst_goes_to_earlier_arrival(self):
        early, late = P(2, 0, 3), P(1, 1, 3)   # lower id arrives later
        self.assertLess(SJF().key(early), SJF().key(late))

    def test_priority_tie_goes_to_earlier_arrival_then_id(self):
        a, b, c = P(3, 0, 9, priority=2), P(1, 1, 1, priority=2), P(2, 1, 1, priority=2)
        self.assertEqual([p.id for p in sorted([b, c, a], key=Priority().key)], [3, 1, 2])

    def test_srtf_uses_remaining_not_burst(self):
        a, b = P(1, 0, 8), P(2, 0, 5)
        a.remaining = 2
        self.assertLess(SRTF().key(a), SRTF().key(b))

    def test_preemptive_flags(self):
        self.assertEqual([s.preemptive for s in (FCFS(), SJF(), SRTF(), Priority(), PreemptivePriority())],
                         [False, False, True, False, True])


if __name__ == "__main__":
    unittest.main()
