import random

import config

from core.engine import WaveSim, run_wave
from core.hospital import HospitalMap
from core.metrics import compute
from core.player_log import replay
from core.run import RunState
from core.schedulers import SJF, SRTF, Decision, PlayerChoice


def play_randomly(patients, travel, seed, allow_interrupt):
    """A fake Mode 2 player: clicks a random waiting patient now and then."""
    rng = random.Random(seed)
    sim = WaveSim(patients, config.WAVE_LENGTH, travel=travel)
    player = PlayerChoice()
    while not sim.over and not sim.all_resolved:
        if sim.ready and rng.random() < 0.4:
            pick = rng.choice(sim.ready)
            busy = sim.current is not None or sim.switch_left > 0
            player.decide(sim.t, pick.id, interrupt=busy and allow_interrupt)
        sim.step(player)
    return sim.finish(PlayerChoice.name), player.decisions


def test_player_log_rebuilds_the_exact_same_run():
    travel = HospitalMap().walk_ticks
    run = RunState(seed=8)
    for trial in range(30):
        run.wave = 1 + trial % 4
        live, log = play_randomly(run.patients(), travel, trial, allow_interrupt=trial % 2 == 0)
        again = replay(run.patients(), log, config.WAVE_LENGTH, travel)
        assert again.timeline == live.timeline        # same format the engine produces
        assert again.events == live.events
        assert compute(again).avg_waiting == compute(live).avg_waiting


def test_decisions_are_logged_with_their_tick():
    p = PlayerChoice()
    p.decide(0, 3, False)
    p.decide(4, 1, True)
    assert p.decisions == [Decision(0, 3, False), Decision(4, 1, True)]


def test_optimal_run_uses_same_patients_and_walking():
    run = RunState(seed=5)
    run.wave = 3
    live, _ = play_randomly(run.patients(), run.travel, 1, allow_interrupt=True)
    rec = run.record(compute(live), PlayerChoice.name, preemptive=True)
    srtf = run_wave(run.patients(), SRTF(), config.WAVE_LENGTH, travel=run.travel)
    assert rec.optimal.algorithm == "SRTF" and rec.optimal.timeline == srtf.timeline
    rec2 = run.record(compute(live), PlayerChoice.name, preemptive=False)
    assert rec2.optimal.timeline == run_wave(run.patients(), SJF(), config.WAVE_LENGTH, travel=run.travel).timeline
