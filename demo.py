"""Run one wave through all 5 algorithms and print Gantt charts and metrics.

    python demo.py                 # wave 1, random seed
    python demo.py 3               # wave 3
    python demo.py 3 42            # wave 3, seed 42 (reproducible)
    python demo.py example         # the hand-checked Wave 3 example (see tests)
"""
import random
import sys

import config
from core.comparator import compare
from core.engine import SWITCH
from core.patient import priority_to_pips
from core.wave_gen import example_wave, generate_wave


def gantt_bar(blocks):
    """Text Gantt: | P1 0-4 | P2 4-7 | ..."""
    def name(pid):
        return "idle" if pid is None else "CS" if pid == SWITCH else f"P{pid}"
    return "| " + " | ".join(f"{name(b.patient_id)} {b.start}-{b.end}" for b in blocks) + " |"


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "example":
        patients, title = example_wave(), "Wave 3 example (hand-checked in tests/test_wave3_example.py)"
    else:
        wave = int(sys.argv[1]) if len(sys.argv) > 1 else 1
        seed = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(10_000)
        patients, title = generate_wave(wave, seed), f"Wave {wave}, seed {seed}"

    print(f"{title}, wave length {config.WAVE_LENGTH}\n")
    print("id  arrival  burst  PR(1=most urgent)  gems  deadline(start before)")
    for p in patients:
        print(f"{p.id:>2}  {p.arrival:>7}  {p.burst:>5}  {p.priority:>17}  {priority_to_pips(p.priority):>4}"
              f"  {p.deadline:>8} ({p.deadline_time})")

    c = compare(patients)
    for name, m in c.results.items():
        print(f"\n=== {name} ===")
        print(gantt_bar(m.gantt))
        print("id   WT  TAT   RT  died")
        for pm in m.patients:
            print(f"{pm.id:>2} {pm.waiting:>4} {pm.turnaround:>4} {pm.response:>4}  {'yes' if pm.died else ''}")
        print(f"avg WT {m.avg_waiting:.3f}  avg TAT {m.avg_turnaround:.3f}  "
              f"avg RT {m.avg_response:.3f}  deaths {m.deaths}")

    print("\nSide by side (sorted by avg WT, then avg TAT, then deaths):")
    print(f"{'algorithm':<20} {'avg WT':>7} {'avg TAT':>8} {'avg RT':>7} {'deaths':>6}")
    for m in c.ranking():
        print(f"{m.algorithm:<20} {m.avg_waiting:>7.3f} {m.avg_turnaround:>8.3f} {m.avg_response:>7.3f} {m.deaths:>6}")
    print(f"\noptimal non-preemptive: {c.optimal(False).algorithm}   optimal preemptive: "
          f"{c.optimal(True).algorithm}   most efficient: {c.most_efficient().algorithm}")


if __name__ == "__main__":
    main()
