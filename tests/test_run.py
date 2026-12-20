import config
from core import schedulers as S
from core.engine import run_wave
from core.metrics import compute
from core.run import RunState


def play_wave(run, scheduler):
    m = compute(run_wave(run.patients(), scheduler, travel=run.travel))
    return run.record(m, scheduler.name, scheduler.preemptive)


def test_same_seed_same_run_and_characters():
    a, b = RunState(seed=5), RunState(seed=5)
    assert [(p.arrival, p.burst) for p in a.patients()] == [(p.arrival, p.burst) for p in b.patients()]
    assert a.characters() == b.characters()
    assert len(set(a.characters().values())) == config.WAVE_SIZE   # no repeated art in one wave


def test_run_lasts_total_waves_and_deaths_never_end_it():
    run = RunState(seed=11)
    for w in range(1, config.TOTAL_WAVES + 1):
        assert run.wave == w
        rec = play_wave(run, S.FCFS())
        assert rec.optimal.algorithm == "SJF"          # FCFS is non-preemptive
        if not run.is_last_wave:
            run.next_wave()
    assert run.is_last_wave and len(run.records) == config.TOTAL_WAVES
    assert run.total_deaths == sum(r.player.deaths for r in run.records)
    assert run.total_score == round(sum(r.score.total for r in run.records), 1)


def test_preemptive_choice_is_scored_against_srtf_and_srtf_scores_full():
    run = RunState(seed=3)
    rec = play_wave(run, S.SRTF())
    assert rec.optimal.algorithm == "SRTF" and rec.score.total == 100


def test_final_ranking_orders_by_wait_then_turnaround_then_deaths():
    run = RunState(seed=21)
    for _ in range(config.TOTAL_WAVES):
        play_wave(run, S.SJF())
        run.next_wave()
    ranking = run.final_ranking()
    assert len(ranking) == 5
    keys = [(round(t.avg_waiting, 6), round(t.avg_turnaround, 6), t.deaths) for t in ranking]
    assert keys == sorted(keys)
    sjf = next(t for t in ranking if t.algorithm == "SJF")
    you = run.player_totals()
    assert (you.avg_waiting, you.deaths) == (sjf.avg_waiting, sjf.deaths)   # the player played SJF


def test_both_modes_see_identical_waves_for_the_same_seed():
    watch, play = RunState(seed=42, mode=config.MODE_WATCH), RunState(seed=42, mode=config.MODE_PLAY)
    for w in range(1, config.TOTAL_WAVES + 1):
        watch.wave = play.wave = w
        key = lambda run: [(p.id, p.arrival, p.burst, p.priority, p.deadline) for p in run.patients()]
        assert key(watch) == key(play)
        assert watch.characters() == play.characters()


def test_mode2_preemption_only_in_later_waves():
    run = RunState(seed=1)
    allowed = []
    for w in range(1, config.TOTAL_WAVES + 1):
        run.wave = w
        allowed.append(run.preemption_allowed)
    assert allowed == [w >= config.MODE2_PREEMPTION_FROM_WAVE for w in range(1, config.TOTAL_WAVES + 1)]
