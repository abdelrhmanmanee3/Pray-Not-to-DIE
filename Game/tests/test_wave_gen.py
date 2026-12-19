import unittest

import config
from core.wave_gen import generate_wave


def sig(w):
    return [(p.id, p.arrival, p.burst, p.priority, p.deadline) for p in w]


class TestWaveGen(unittest.TestCase):
    def test_size_ids_and_arrival_order(self):
        for n in (1, 2, 3, 7):
            w = generate_wave(n, seed=1)
            self.assertEqual([p.id for p in w], list(range(1, config.WAVE_SIZE + 1)))
            self.assertEqual([p.arrival for p in w], sorted(p.arrival for p in w))

    def test_someone_always_arrives_at_zero(self):
        for n in range(1, 15):
            for seed in range(100):
                w = generate_wave(n, seed=seed)
                self.assertEqual(w[0].arrival, 0)
                self.assertEqual(min(p.arrival for p in w), 0)

    def test_ranges(self):
        for n in range(1, 12):
            for p in generate_wave(n, seed=n):
                self.assertTrue(0 <= p.arrival < config.WAVE_LENGTH)
                self.assertTrue(config.PRIORITY_RANGE[0] <= p.priority <= config.PRIORITY_RANGE[1])
                self.assertTrue(config.DEADLINE_RANGE[0] <= p.deadline <= config.DEADLINE_RANGE[1])

    def test_wave1_short_wave2_long(self):
        self.assertTrue(all(config.SHORT_BURST[0] <= p.burst <= config.SHORT_BURST[1]
                            for p in generate_wave(1, seed=5)))
        self.assertTrue(all(config.LONG_BURST[0] <= p.burst <= config.LONG_BURST[1]
                            for p in generate_wave(2, seed=5)))

    def test_wave3_plus_is_mixed_with_tighter_deadlines(self):
        w = generate_wave(3, seed=2)
        self.assertTrue(all(p.deadline <= config.DEADLINE_RANGE[1] - config.DEADLINE_TIGHTEN_PER_WAVE for p in w))
        bursts = {p.burst for w_ in (generate_wave(4, seed=s) for s in range(20)) for p in w_}
        self.assertTrue(any(b <= config.SHORT_BURST[1] for b in bursts))
        self.assertTrue(any(b >= config.LONG_BURST[0] for b in bursts))

    def test_seed_reproducible(self):
        self.assertEqual(sig(generate_wave(4, seed=42)), sig(generate_wave(4, seed=42)))
        self.assertNotEqual(sig(generate_wave(4, seed=42)), sig(generate_wave(4, seed=43)))


if __name__ == "__main__":
    unittest.main()
