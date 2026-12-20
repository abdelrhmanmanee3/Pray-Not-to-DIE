"""Scheduling metrics for one finished wave (the classic OS formulas).

For a patient who was HEALED:
    turnaround = finish - arrival          (time spent in the system)
    waiting    = turnaround - burst        (time in the ready queue)
    response   = first start - arrival     (time until the CPU first saw it)
For a patient who DIED we measure up to the moment of death, so letting
someone die never makes the averages look better:
    turnaround = death - arrival
    waiting    = turnaround - treatment received
    response   = (first start, or death if never started) - arrival
"""
from dataclasses import dataclass
from typing import List, NamedTuple, Optional, Union

import config
from core.engine import SWITCH, WaveResult
from core.patient import Patient, Status


@dataclass
class PatientMetrics:
    id: int
    arrival: int
    burst: int
    priority: int
    start: Optional[int]
    end: int                # finish time, or death time
    died: bool
    waiting: int
    turnaround: int
    response: int


class GanttBlock(NamedTuple):
    patient_id: Union[int, str, None]   # None = idle, engine.SWITCH = context switch
    start: int
    end: int


@dataclass
class WaveMetrics:
    algorithm: str
    patients: List[PatientMetrics]
    avg_waiting: float
    avg_turnaround: float
    avg_response: float
    deaths: int
    starved: int                        # survivors who waited longer than STARVATION_LIMIT
    gantt: List[GanttBlock]
    timeline: list
    switch_ticks: int = 0               # context-switch ticks (doctor walking), CPU did no work
    ignored_critical: int = 0           # critical patients who waited while a less urgent one was treated
    switches: int = 0                   # context switches: how many times the doctor walked to another bed


def patient_metrics(p: Patient) -> PatientMetrics:
    if p.status is Status.HEALED:
        end, died = p.finish_time, False
    elif p.status is Status.DEAD:
        end, died = p.death_time, True
    else:
        raise ValueError(f"Patient {p.id} is not finished yet ({p.status.value})")
    turnaround = end - p.arrival
    waiting = turnaround - p.treated
    first = p.start_time if p.start_time is not None else end
    return PatientMetrics(p.id, p.arrival, p.burst, p.priority, p.start_time, end, died,
                          waiting, turnaround, first - p.arrival)


def gantt_blocks(timeline) -> List[GanttBlock]:
    """Merge equal neighbouring ticks: [1,1,2,None] -> (1,0,2) (2,2,3) (None,3,4).
    Trailing idle time after the last patient is left out."""
    blocks: List[GanttBlock] = []
    for t, pid in enumerate(timeline):
        if blocks and blocks[-1].patient_id == pid:
            blocks[-1] = blocks[-1]._replace(end=t + 1)
        else:
            blocks.append(GanttBlock(pid, t, t + 1))
    while blocks and blocks[-1].patient_id is None:
        blocks.pop()
    return blocks


def _avg(values) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def compute(result: WaveResult) -> WaveMetrics:
    per = [patient_metrics(p) for p in result.patients]
    return WaveMetrics(
        algorithm=result.scheduler_name,
        patients=per,
        avg_waiting=_avg(m.waiting for m in per),
        avg_turnaround=_avg(m.turnaround for m in per),
        avg_response=_avg(m.response for m in per),
        deaths=sum(m.died for m in per),
        starved=sum(1 for m in per if not m.died and m.waiting > config.STARVATION_LIMIT),
        gantt=gantt_blocks(result.timeline),
        timeline=list(result.timeline),
        switch_ticks=result.timeline.count(SWITCH),
        ignored_critical=ignored_critical(per, result.timeline),
        switches=sum(1 for e in result.events if e.kind == "switch"),
    )


def ignored_critical(per: List[PatientMetrics], timeline) -> int:
    """How many critical patients (priority CRITICAL_PRIORITY) were left waiting in
    the ready queue during a tick in which a LESS urgent patient was treated.
    (Priority inversion from the player's point of view.)"""
    prio = {m.id: m.priority for m in per}
    ignored = set()
    for t, pid in enumerate(timeline):
        if not isinstance(pid, int):
            continue                                   # idle or walking: nobody is preferred
        for m in per:
            waiting_now = m.arrival <= t < m.end and m.id != pid
            if m.priority == config.CRITICAL_PRIORITY and waiting_now and prio[pid] > m.priority:
                ignored.add(m.id)
    return len(ignored)
