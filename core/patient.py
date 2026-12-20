from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from config import PRIORITY_PIPS_MAX


class Status(Enum):
    PENDING = "pending"        # has not arrived yet
    WAITING = "waiting"        # in the queue, treatment not started
    TREATING = "treating"      # treatment started, not finished (running or interrupted)
    HEALED = "healed"          # treatment finished before the wave ended
    DEAD = "dead"              # missed the deadline, or treatment unfinished at wave end


@dataclass(eq=False)  # identity comparison: two patients are never "equal"
class Patient:
    id: int
    arrival: int
    burst: int
    priority: int      # 1 = most urgent
    deadline: int      # ticks after arrival within which treatment must start

    remaining: int = field(init=False)
    start_time: Optional[int] = None    # first tick of treatment
    finish_time: Optional[int] = None   # completion time (end of last treated tick)
    death_time: Optional[int] = None
    status: Status = Status.PENDING

    def __post_init__(self):
        if self.burst < 1 or self.deadline < 1 or self.arrival < 0:
            raise ValueError(f"Invalid patient {self.id}: arrival>=0, burst>=1, deadline>=1 required")
        self.remaining = self.burst

    @property
    def treated(self) -> int:
        return self.burst - self.remaining

    @property
    def deadline_time(self) -> int:
        """Absolute time at which an unstarted patient is already dead."""
        return self.arrival + self.deadline

    def fresh_copy(self) -> "Patient":
        """Same input attributes, all progress reset (used by the engine and comparator)."""
        return Patient(self.id, self.arrival, self.burst, self.priority, self.deadline)


# The engine uses 1 = most urgent. The game shows priority as gems where
# more gems = more urgent, so the two are mirror images of each other.
def priority_to_pips(priority: int) -> int:
    return PRIORITY_PIPS_MAX + 1 - priority


def pips_to_priority(pips: int) -> int:
    return PRIORITY_PIPS_MAX + 1 - pips
