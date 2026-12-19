"""Run one generated wave through all 5 algorithms and print the results.

    python demo.py                 # wave 1, random seed
    python demo.py 3               # wave 3
    python demo.py 3 42            # wave 3, seed 42 (reproducible)
"""
import random
import sys

import config
from core.engine import run_wave
from core.schedulers import all_schedulers
from core.wave_gen import generate_wave


def gantt(timeline):
    cells = ["." if pid is None else str(pid) for pid in timeline]
    return " ".join(f"{c:>2}" for c in cells)


def main():
    wave = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(10_000)
    patients = generate_wave(wave, seed)

    print(f"Wave {wave}, seed {seed}, wave length {config.WAVE_LENGTH}\n")
    print("id  arrival  burst  priority  deadline(start before)")
    for p in patients:
        print(f"{p.id:>2}  {p.arrival:>7}  {p.burst:>5}  {p.priority:>8}  {p.deadline:>8} ({p.deadline_time})")

    for sched in all_schedulers():
        r = run_wave(patients, sched)
        print(f"\n=== {sched.name}: {r.survivors} survived, {r.deaths} died ===")
        print("time " + " ".join(f"{t:>2}" for t in range(r.wave_length)))
        print("CPU  " + gantt(r.timeline))
        print("id  status   start  finish/death")
        for p in r.patients:
            end = p.finish_time if p.finish_time is not None else p.death_time
            start = "-" if p.start_time is None else p.start_time
            print(f"{p.id:>2}  {p.status.value:<7}  {start:>5}  {end}")


if __name__ == "__main__":
    main()
