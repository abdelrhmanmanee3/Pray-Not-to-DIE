"""Tick-based simulation of one wave. No graphics, no real-time waiting:
the UI replays `timeline`/`events`; the comparator can run all algorithms instantly.

Per tick t (0 .. wave_length-1), in this exact order:
  1. arrivals    - patients with arrival == t join the queue
  2. expiry      - unstarted patients with t >= arrival + deadline die
  3. selection   - the scheduler picks who is treated
  4. treatment   - the chosen patient is treated for 1 unit
At wave end, every patient still in the queue dies (never started, or started but unfinished).
"""
from dataclasses import dataclass
from typing import List, NamedTuple, Optional

import config
from core.patient import Patient, Status
from core.schedulers import Scheduler


class Event(NamedTuple):
    t: int
    kind: str          # arrive | start | preempt | finish | death
    patient_id: int


@dataclass
class WaveResult:
    scheduler_name: str
    wave_length: int
    patients: List[Patient]                 # processed copies; inputs are never modified
    timeline: List[Optional[int]]           # patient id treated in each tick, None = idle
    events: List[Event]

    def _count(self, status: Status) -> int:
        return sum(1 for p in self.patients if p.status is status)

    @property
    def survivors(self) -> int:
        return self._count(Status.HEALED)

    @property
    def deaths(self) -> int:
        return self._count(Status.DEAD)


def run_wave(patients: List[Patient], scheduler: Scheduler,
             wave_length: int = config.WAVE_LENGTH) -> WaveResult:
    pts = sorted((p.fresh_copy() for p in patients), key=lambda p: p.id)
    if len({p.id for p in pts}) != len(pts):
        raise ValueError("Patient ids must be unique")
    for p in pts:
        if not 0 <= p.arrival < wave_length:
            raise ValueError(f"Patient {p.id} arrives outside the wave (0..{wave_length - 1})")

    ready: List[Patient] = []
    current: Optional[Patient] = None
    timeline: List[Optional[int]] = []
    events: List[Event] = []

    for t in range(wave_length):
        # 1. arrivals
        for p in pts:
            if p.arrival == t:
                p.status = Status.WAITING
                ready.append(p)
                events.append(Event(t, "arrive", p.id))

        # 2. expiry (only patients whose treatment has not started)
        for p in list(ready):
            if p.start_time is None and t >= p.deadline_time:
                p.status = Status.DEAD
                p.death_time = p.deadline_time
                ready.remove(p)
                events.append(Event(p.deadline_time, "death", p.id))

        # 3. selection
        chosen = scheduler.select(ready, current)
        if current is not None and chosen is not current:
            events.append(Event(t, "preempt", current.id))

        # 4. treatment
        if chosen is None:
            timeline.append(None)
            current = None
            continue

        if chosen.start_time is None:
            chosen.start_time = t
            chosen.status = Status.TREATING
            events.append(Event(t, "start", chosen.id))
        chosen.remaining -= 1
        timeline.append(chosen.id)

        if chosen.remaining == 0:
            chosen.finish_time = t + 1
            chosen.status = Status.HEALED
            ready.remove(chosen)
            events.append(Event(t + 1, "finish", chosen.id))
            current = None
        else:
            current = chosen

    # wave end
    # (start_time stays set for those who had started, so metrics can tell them apart)
    for p in ready:
        p.status = Status.DEAD
        p.death_time = wave_length
        events.append(Event(wave_length, "death", p.id))

    return WaveResult(scheduler.name, wave_length, pts, timeline, events)
