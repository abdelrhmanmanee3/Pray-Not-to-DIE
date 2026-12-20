"""The player log (pure logic, no pygame).

Mode 2 records every click as a Decision(t, patient_id, interrupt). Feeding the
same decisions to a fresh WaveSim at the same ticks rebuilds the exact same
run, so the player's wave is a normal WaveResult (timeline + events) that the
comparator and metrics treat like any other algorithm.
"""
from typing import List

import config
from core.engine import WaveResult, WaveSim
from core.patient import Patient
from core.schedulers import Decision, PlayerChoice


def replay(patients: List[Patient], decisions: List[Decision],
           wave_length: int = config.WAVE_LENGTH, travel=None) -> WaveResult:
    sim = WaveSim(patients, wave_length, travel=travel)
    player = PlayerChoice()
    todo = sorted(decisions, key=lambda d: d.t)          # stable: same-tick clicks keep their order
    i = 0
    while not sim.over and not sim.all_resolved:
        while i < len(todo) and todo[i].t <= sim.t:
            player.decide(*todo[i])
            i += 1
        sim.step(player)
    return sim.finish(PlayerChoice.name)
