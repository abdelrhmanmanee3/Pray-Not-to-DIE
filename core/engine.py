"""Tick-based simulation of one wave. No graphics, no real-time waiting:
the UI replays `timeline`/`events`; the comparator can run all algorithms instantly.

OS view: the doctor is the CPU, `ready` is the ready queue, one tick is one
unit of CPU time, and `scheduler.select()` is the short-term scheduler.

Per tick t (0 .. wave_length-1), in this exact order:
  1. arrivals    - patients with arrival == t join the queue
  2. expiry      - unstarted patients with t >= arrival + deadline die
  3. selection   - the scheduler picks who is treated
  4. treatment   - the chosen patient is treated for 1 unit
At wave end, every patient still in the queue dies (never started, or started but unfinished).

Context switch = the doctor walking. With a `travel` function (from the hospital
map), each time the doctor goes to a patient in a different bed he first walks
there; those ticks are marked SWITCH and nobody is treated. The walk itself is
not interrupted; a preemptive scheduler can change its mind once he arrives.

`WaveSim` runs one tick per `step()` call, so the game can stop between ticks
(Mode 2 waits for the player). `run_wave()` simply steps to the end.
"""
from dataclasses import dataclass
from typing import Callable, List, NamedTuple, Optional, Union

import config
from core.patient import Patient, Status
from core.schedulers import Scheduler

SWITCH = "CS"   # timeline mark for a context-switch tick (doctor walking, nobody treated)

# travel(from_patient_id or None for the desk, to_patient_id) -> walking ticks
Travel = Callable[[Optional[int], int], int]


class Event(NamedTuple):
    t: int
    kind: str          # arrive | start | preempt | switch | finish | death
    patient_id: int


class Walk(NamedTuple):
    """The doctor walks during ticks start .. end-1 (None = from his desk)."""
    start: int
    end: int
    from_id: Optional[int]
    to_id: int


@dataclass
class WaveResult:
    scheduler_name: str
    wave_length: int
    patients: List[Patient]                 # processed copies; inputs are never modified
    timeline: List[Union[int, str, None]]   # patient id per tick, None = idle, SWITCH = context switch
    events: List[Event]
    walks: List[Walk]

    def _count(self, status: Status) -> int:
        return sum(1 for p in self.patients if p.status is status)

    @property
    def survivors(self) -> int:
        return self._count(Status.HEALED)

    @property
    def deaths(self) -> int:
        return self._count(Status.DEAD)


class WaveSim:
    """One wave, advanced one tick per step().

    context_switch: ticks lost each time the running patient is preempted.
    travel: walking ticks between beds; when given it replaces context_switch.
    Both off (the default) is the classic textbook behaviour.
    """

    def __init__(self, patients: List[Patient], wave_length: int = config.WAVE_LENGTH,
                 context_switch: int = 0, travel: Optional[Travel] = None):
        pts = sorted((p.fresh_copy() for p in patients), key=lambda p: p.id)
        if len({p.id for p in pts}) != len(pts):
            raise ValueError("Patient ids must be unique")
        for p in pts:
            if not 0 <= p.arrival < wave_length:
                raise ValueError(f"Patient {p.id} arrives outside the wave (0..{wave_length - 1})")
        self.patients = pts
        self.wave_length = wave_length
        self.context_switch = context_switch
        self.travel = travel
        self.doctor_at: Optional[int] = None          # bed (= patient id) he stands at; None = desk
        self.walks: List[Walk] = []
        self.t = 0                                    # next tick to simulate
        self.ready: List[Patient] = []                # the ready queue
        self.current: Optional[Patient] = None        # treated last tick and not finished
        self.timeline: List[Union[int, str, None]] = []
        self.events: List[Event] = []
        self.switch_left = 0                          # context-switch ticks still to pay
        self.switch_to: Optional[Patient] = None      # who gets the doctor after the switch
        self.preemptions = 0
        self.finished = False

    @property
    def over(self) -> bool:
        return self.t >= self.wave_length

    @property
    def all_resolved(self) -> bool:
        """Everyone healed or dead: nothing left to simulate."""
        return all(p.status in (Status.HEALED, Status.DEAD) for p in self.patients)

    def step(self, scheduler: Scheduler) -> None:
        """Simulate tick self.t, then move to the next tick."""
        t = self.t
        self.t += 1

        # 1. arrivals: a new process enters the ready queue
        for p in self.patients:
            if p.arrival == t:
                p.status = Status.WAITING
                self.ready.append(p)
                self.events.append(Event(t, "arrive", p.id))

        # 2. expiry (only patients whose treatment has not started)
        #    = starvation taken to the extreme: waited too long without the CPU
        for p in list(self.ready):
            if p.start_time is None and t >= p.deadline_time:
                p.status = Status.DEAD
                p.death_time = p.deadline_time
                self.ready.remove(p)
                self.events.append(Event(p.deadline_time, "death", p.id))
                if p is self.current:
                    # only possible after a context switch handed the doctor to a patient
                    # who had not started yet: a dead patient cannot stay on the CPU
                    self.current = None

        # 3. selection by the short-term scheduler (skipped during a context switch)
        chosen = None
        if self.switch_left == 0:
            chosen = scheduler.select(self.ready, self.current)
            preempting = self.current is not None and chosen is not self.current
            if preempting:
                self.events.append(Event(t, "preempt", self.current.id))
                self.preemptions += 1
            if chosen is not None and chosen is not self.current:
                cost = self.switch_cost(chosen, preempting)
                if cost > 0:
                    # saving one patient's state and loading another's costs time
                    self.events.append(Event(t, "switch", chosen.id))
                    if self.travel is not None:
                        self.walks.append(Walk(t, t + cost, self.doctor_at, chosen.id))
                    self.switch_left = cost
                    self.switch_to = chosen
                    self.current = None

        # context switch: the CPU does no useful work this tick
        if self.switch_left > 0:
            self.switch_left -= 1
            self.timeline.append(SWITCH)
            if self.switch_left == 0:
                self.doctor_at = self.switch_to.id          # arrived, even if that patient died meanwhile
                self.current = self.switch_to if self.switch_to in self.ready else None
                self.switch_to = None
            return

        # 4. treatment: the chosen patient holds the CPU for one tick
        if chosen is None:
            self.timeline.append(None)
            self.current = None
            return

        if chosen.start_time is None:
            chosen.start_time = t
            chosen.status = Status.TREATING
            self.events.append(Event(t, "start", chosen.id))
        chosen.remaining -= 1
        self.timeline.append(chosen.id)

        if chosen.remaining == 0:
            chosen.finish_time = t + 1
            chosen.status = Status.HEALED
            self.ready.remove(chosen)
            self.events.append(Event(t + 1, "finish", chosen.id))
            self.current = None
        else:
            self.current = chosen

    def switch_cost(self, chosen: Patient, preempting: bool) -> int:
        """Ticks lost before the doctor can treat `chosen`."""
        if self.travel is not None:
            return 0 if chosen.id == self.doctor_at else self.travel(self.doctor_at, chosen.id)
        return self.context_switch if preempting else 0

    def finish(self, scheduler_name: str) -> WaveResult:
        """End the wave at the current tick and return the result. Everyone still
        in the queue dies. (start_time stays set for those who had started, so
        metrics can tell them apart.)"""
        if not self.finished:
            self.finished = True
            for p in self.ready:
                p.status = Status.DEAD
                p.death_time = self.t
                self.events.append(Event(self.t, "death", p.id))
            self.ready.clear()
        return WaveResult(scheduler_name, self.wave_length, self.patients, self.timeline, self.events,
                          self.walks)


def run_wave(patients: List[Patient], scheduler: Scheduler, wave_length: int = config.WAVE_LENGTH,
             context_switch: int = 0, travel: Optional[Travel] = None) -> WaveResult:
    sim = WaveSim(patients, wave_length, context_switch, travel)
    while not sim.over:
        sim.step(scheduler)
    return sim.finish(scheduler.name)
