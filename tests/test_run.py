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


# ---------------------------------------------------------------- Phase 4: run state
import random as _random

from core.player_log import replay
from core.run import delete_save, load_run, save_run


def bot_wave(run, rng):
    """Play the current wave: Mode 1 = the chosen algorithm, Mode 2 = random clicks."""
    from core.engine import WaveSim
    from core.schedulers import PlayerChoice, all_schedulers
    if run.mode == config.MODE_WATCH:
        sched = all_schedulers()[run.algorithm_index]
        return run.record(compute(run_wave(run.patients(), sched, travel=run.travel)), sched.name,
                          sched.preemptive)
    sim, player = WaveSim(run.patients(), travel=run.travel), PlayerChoice()
    while not sim.over and not sim.all_resolved:
        if sim.ready and rng.random() < 0.5:
            busy = sim.current is not None or sim.switch_left > 0
            player.decide(sim.t, rng.choice(sim.ready).id, busy and run.preemption_allowed)
        sim.step(player)
    return run.record(compute(sim.finish("You")), "You", run.preemption_allowed, player.decisions)


def play_run(run, rng, waves):
    for _ in range(waves):
        bot_wave(run, rng)
        if not run.is_last_wave:
            run.next_wave()


def test_outcome_boundaries_nobody_loses():
    run = RunState(seed=4)
    rng = _random.Random(0)
    for w in range(1, config.TOTAL_WAVES):
        bot_wave(run, rng)
        assert run.outcome() is None and run.outcome(left=True) == "left"     # waves 1..3 done
        run.next_wave()
    bot_wave(run, rng)                                                         # the last wave
    assert run.outcome() == "victory" and run.outcome(left=True) == "victory"


def test_many_deaths_and_zero_scores_still_end_in_victory():
    run = RunState(seed=4)
    rng = _random.Random(1)
    play_run(run, rng, config.TOTAL_WAVES)
    for r in run.records:                       # pretend every wave went as badly as possible
        r.score.total, r.score.stars = 0, 0
    assert run.outcome() == "victory" and run.total_score == 0


def test_totals_retries_and_best_wave():
    run = RunState(seed=9, mode=config.MODE_PLAY)
    rng = _random.Random(2)
    bot_wave(run, rng)
    run.retry_wave()                            # replay wave 1
    assert (run.retries, len(run.records), run.wave) == (1, 0, 1)
    play_run(run, rng, config.TOTAL_WAVES)
    assert run.total_healed + run.total_deaths == config.TOTAL_WAVES * config.WAVE_SIZE
    assert run.total_stars == sum(s for _, _, s in run.wave_scores())
    assert run.best_wave().score.total == max(sc for _, sc, _ in run.wave_scores())
    assert [w for w, _, _ in run.wave_scores()] == list(range(1, config.TOTAL_WAVES + 1))


def test_save_and_resume_give_identical_scores(tmp_path):
    for mode in (config.MODE_WATCH, config.MODE_PLAY):
        run = RunState(seed=13, mode=mode, algorithm_index=2)
        rng = _random.Random(3)
        play_run(run, rng, 2)                   # two waves done, now on wave 3
        run.retries = 2
        path = str(tmp_path / f"{mode}.json")
        save_run(run, path)
        assert len(open(path).read()) < 3000    # small file: seed + decisions only
        back = load_run(path)
        assert (back.seed, back.mode, back.retries, back.wave) == (13, mode, 2, 3)
        assert back.wave_scores() == run.wave_scores()
        assert [r.player.timeline for r in back.records] == [r.player.timeline for r in run.records]
        delete_save(path)
        assert load_run(path) is None           # no save -> nothing to resume


def test_broken_save_file_is_ignored(tmp_path):
    path = tmp_path / "save.json"
    path.write_text("{not json")
    assert load_run(str(path)) is None
