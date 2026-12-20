from core import schedulers as S
from core.engine import SWITCH, WaveSim, run_wave
from core.metrics import GanttBlock, compute, gantt_blocks
from core.patient import pips_to_priority, priority_to_pips
from tests.helpers import P


def test_dead_patients_are_measured_until_death():
    # wave length 6, FCFS: P1 0-4 healed; P2 starts 4, dies unfinished at 6; P3 never starts, dies at 6
    m = compute(run_wave([P(1, 0, 4), P(2, 1, 4), P(3, 2, 1)], S.FCFS(), 6))
    p1, p2, p3 = m.patients
    assert (p1.turnaround, p1.waiting, p1.response, p1.died) == (4, 0, 0, False)
    assert (p2.turnaround, p2.waiting, p2.response, p2.died) == (5, 3, 3, True)   # 2 of 4 treated
    assert (p3.turnaround, p3.waiting, p3.response, p3.died) == (4, 4, 4, True)
    assert m.deaths == 2


def test_gantt_blocks_merge_and_drop_trailing_idle():
    assert gantt_blocks([None, 1, 1, SWITCH, 2, None, 2, None, None]) == [
        GanttBlock(None, 0, 1), GanttBlock(1, 1, 3), GanttBlock(SWITCH, 3, 4),
        GanttBlock(2, 4, 5), GanttBlock(None, 5, 6), GanttBlock(2, 6, 7)]


def test_pips_mirror_priority():
    assert [priority_to_pips(p) for p in (1, 2, 3, 4, 5)] == [5, 4, 3, 2, 1]
    assert all(pips_to_priority(priority_to_pips(p)) == p for p in range(1, 6))


def test_player_preemption_costs_a_context_switch_tick():
    sim = WaveSim([P(1, 0, 5), P(2, 1, 2)], 20, context_switch=1)
    you = S.PlayerChoice()
    you.next_id = 1
    sim.step(you)                              # t0: P1
    you.next_id, you.interrupt = 2, True
    sim.step(you)                              # t1: switching to P2
    sim.step(you)                              # t2: P2
    sim.step(you)                              # t3: P2 finishes at 4
    sim.step(you)                              # t4: nobody picked -> doctor idles
    you.next_id = 1
    while not sim.all_resolved:
        sim.step(you)                          # t5-8: P1 resumes, finishes at 9
    m = compute(sim.finish("You"))
    assert sim.timeline == [1, SWITCH, 2, 2, None, 1, 1, 1, 1]
    assert sim.preemptions == 1
    assert [(p.turnaround, p.waiting, p.response) for p in m.patients] == [(9, 4, 0), (3, 1, 1)]


def test_player_pick_without_interrupt_waits_for_the_doctor():
    sim = WaveSim([P(1, 0, 3), P(2, 1, 1)], 20, context_switch=1)
    you = S.PlayerChoice()
    you.next_id = 1
    sim.step(you)
    you.next_id = 2                            # picked, but no interrupt
    while not sim.all_resolved:
        sim.step(you)
    assert sim.timeline == [1, 1, 1, 2]
    assert sim.preemptions == 0


def test_player_idle_doctor_lets_deadline_pass():
    sim = WaveSim([P(1, 0, 2, deadline=3)], 20)
    you = S.PlayerChoice()
    for _ in range(3):
        sim.step(you)                          # nobody is ever picked
    sim.step(you)                              # t3: deadline reached -> dead
    assert sim.all_resolved and sim.patients[0].death_time == 3


def test_patient_dying_right_after_a_context_switch_is_not_treated():
    # Regression (Mode 2 crash): P2 must start before t=2. The player interrupts P1 at
    # t=1, the switch tick hands the doctor to P2, but at t=2 P2's deadline is reached.
    sim = WaveSim([P(1, 0, 5), P(2, 1, 2, deadline=1)], 20, context_switch=1)
    you = S.PlayerChoice()
    you.next_id = 1
    sim.step(you)                              # t0: P1
    you.next_id, you.interrupt = 2, True
    sim.step(you)                              # t1: context switch to P2
    sim.step(you)                              # t2: P2 dies -> doctor idle, not treating a dead patient
    p2 = sim.patients[1]
    assert sim.timeline == [1, SWITCH, None]
    assert (p2.status.value, p2.death_time, p2.start_time, p2.remaining) == ("dead", 2, None, 2)
    assert sim.current is None


def test_switch_count_and_compare_table_best_values():
    from core.comparator import compare, compare_table
    from core.hospital import HospitalMap
    from core.wave_gen import example_wave
    travel = HospitalMap().walk_ticks
    c = compare(example_wave(), 60, travel=travel)     # 60 ticks: long enough for all 8 with walking
    fcfs = c.results["FCFS"]
    assert fcfs.switches == 8                          # 8 patients in a row: 8 walks (the first from the desk)
    rows, best = compare_table(c, fcfs, mode_play=False, preemptive=False)
    assert [r.label for r in rows] == list(c.results)  # Mode 1: no extra row, FCFS is the player's row
    assert [r.label for r in rows if r.is_player] == ["FCFS"]
    assert [r.label for r in rows if r.is_optimal] == ["SJF"]
    assert best["avg_waiting"] == round(min(m.avg_waiting for m in c.results.values()), 6)
    rows2, _ = compare_table(c, fcfs, mode_play=True, preemptive=True)
    assert rows2[-1].label == "You" and rows2[-1].is_player and [r.label for r in rows2 if r.is_optimal] == ["SRTF"]
