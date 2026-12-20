"""The five scheduling algorithms.

Every algorithm is a sort key. Ties always resolve to the earlier arrival,
then the lower patient number, so the key is a total order.
`preemptive` decides whether the running patient may be replaced by a better one.
"""
from typing import List, NamedTuple, Optional

from core.patient import Patient


class Scheduler:
    name = "base"
    preemptive = False

    def key(self, p: Patient) -> tuple:
        raise NotImplementedError

    def select(self, ready: List[Patient], current: Optional[Patient]) -> Optional[Patient]:
        """Pick who is treated next tick.

        ready   - everyone alive and untreated-or-partly-treated (includes `current`)
        current - patient treated in the previous tick and not finished, else None
        """
        if not ready:
            return None
        if not self.preemptive and current is not None:
            return current                      # non-preemptive: finish what you started
        return min(ready, key=self.key)


class FCFS(Scheduler):
    name = "FCFS"

    def key(self, p):
        return (p.arrival, p.id)


class SJF(Scheduler):
    name = "SJF"

    def key(self, p):
        return (p.remaining, p.arrival, p.id)


class SRTF(SJF):
    name = "SRTF"
    preemptive = True


class Priority(Scheduler):
    name = "Priority"

    def key(self, p):
        return (p.priority, p.arrival, p.id)


class PreemptivePriority(Priority):
    name = "Preemptive Priority"
    preemptive = True


def all_schedulers() -> List[Scheduler]:
    return [FCFS(), SJF(), SRTF(), Priority(), PreemptivePriority()]


class Decision(NamedTuple):
    """One click in Mode 2: at tick t the player sent the doctor to patient_id."""
    t: int
    patient_id: int
    interrupt: bool


class PlayerChoice(Scheduler):
    """Mode 2: the player is the short-term scheduler.

    The doctor finishes the current patient (non-preemptive) unless the player
    asks to interrupt, and stays idle when nobody has been picked.
    """
    name = "You"

    def __init__(self):
        self.next_id: Optional[int] = None   # patient picked to be treated next
        self.interrupt = False               # True = preempt the running patient now
        self.decisions: List[Decision] = []  # the player log: every click, in order

    def decide(self, t: int, patient_id: int, interrupt: bool) -> None:
        """Record a click made before tick t is simulated; select() applies it."""
        self.decisions.append(Decision(t, patient_id, interrupt))
        self.next_id = patient_id
        self.interrupt = interrupt

    def select(self, ready, current):
        pick = next((p for p in ready if p.id == self.next_id), None)
        if pick is None or pick is current:
            self.next_id = None              # picked patient is gone or already on the CPU
            self.interrupt = False
            return current
        if current is None or self.interrupt:
            self.next_id = None
            self.interrupt = False
            return pick
        return current                       # picked patient waits until the doctor is free
