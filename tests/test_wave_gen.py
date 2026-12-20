"""The designed waves in config.WAVES and the seeded generator."""
import config
from core import schedulers as S
from core.engine import run_wave
from core.hospital import HospitalMap
from core.metrics import compute
from core.wave_gen import generate_wave


def sig(w):
    return [(p.id, p.arrival, p.burst, p.priority, p.deadline) for p in w]


def all_waves(seeds=range(40)):
    for n in range(1, config.TOTAL_WAVES + 1):
        for seed in seeds:
            yield n, config.WAVES[n - 1], generate_wave(n, seed)


def test_every_wave_has_the_table_fields():
    assert config.TOTAL_WAVES == len(config.WAVES) == 4
    for spec in config.WAVES:
        assert {"title", "hint", "arrivals", "bursts", "priorities", "deadline", "special"} <= set(spec)


def test_size_ids_arrival_order_and_first_at_zero():
    for _, _, w in all_waves():
        assert [p.id for p in w] == list(range(1, config.WAVE_SIZE + 1))
        assert [p.arrival for p in w] == sorted(p.arrival for p in w)
        assert w[0].arrival == 0


def test_values_stay_inside_the_wave_row():
    for _, spec, w in all_waves():
        specials = [(f["arrival"], f["burst"], f["priority"]) for f in spec["special"]]
        for p in w:
            if (p.arrival, p.burst, p.priority) in specials:
                continue
            assert spec["bursts"][0] <= p.burst <= spec["bursts"][1]
            assert p.priority in spec["priorities"]
            assert spec["deadline"][0] <= p.deadline <= spec["deadline"][1]
            assert 0 <= p.arrival <= spec["arrivals"][2] < config.WAVE_LENGTH


def test_convoy_has_one_long_patient_first_and_short_ones_behind():
    for seed in range(40):
        w = generate_wave(2, seed)
        assert (w[0].arrival, w[0].burst) == (0, 10)
        assert all(p.burst <= 2 and 1 <= p.arrival <= 5 for p in w[1:])


def test_starvation_wave_starves_the_low_priority_patient_under_priority():
    travel = HospitalMap().walk_ticks
    for seed in range(10):
        pts = generate_wave(3, seed)
        low = next(p for p in pts if p.priority == 5)
        waits = {}
        for sched in (S.FCFS(), S.Priority()):
            m = compute(run_wave(pts, sched, travel=travel))
            waits[sched.name] = next(pm.waiting for pm in m.patients if pm.id == low.id)
        assert waits["Priority"] > config.STARVATION_LIMIT > waits["FCFS"]


def test_rush_hour_everyone_arrives_almost_at_once():
    for seed in range(40):
        assert max(p.arrival for p in generate_wave(4, seed)) <= 2


def test_seed_reproducible_and_different_seeds_differ():
    for n in range(1, config.TOTAL_WAVES + 1):
        assert sig(generate_wave(n, seed=42)) == sig(generate_wave(n, seed=42))
        assert sig(generate_wave(n, seed=42)) != sig(generate_wave(n, seed=43))


def test_every_wave_hints_at_a_real_algorithm_and_cheatsheet_covers_all():
    names = [a[0] for a in config.ALGORITHMS]
    assert all(spec["teaches"] in names for spec in config.WAVES)
    assert set(config.ALGO_HELP) == set(names)


def test_cheatsheet_example_gives_five_different_charts():
    from core.patient import Patient
    from core.schedulers import all_schedulers
    pts = [Patient(i + 1, a, b, pr, 30) for i, (a, b, pr) in enumerate(config.CHEATSHEET_EXAMPLE)]
    charts = {tuple(run_wave(pts, s, 10).timeline) for s in all_schedulers()}
    assert len(charts) == 5
