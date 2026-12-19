"""The five scheduling algorithms.

Every algorithm is a sort key. Ties always resolve to the earlier arrival,
then the lower patient number, so the key is a total order.
`preemptive` decides whether the running patient may be replaced by a better one.
"""
from typing import List, Optional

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
