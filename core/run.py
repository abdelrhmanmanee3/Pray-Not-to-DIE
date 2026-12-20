"""Run state across the waves (pure logic, no pygame).

A run is config.TOTAL_WAVES waves. Nobody loses (user decision): deaths never
end the run; after the last wave the run is a VICTORY and the final screen ranks
the algorithms by efficiency. The only other ending is the player leaving.

Save file: only the seed and, per finished wave, the mode, algorithm and the
Mode 2 decisions. Loading re-simulates each wave (same seed -> same patients),
so the file stays tiny and a resumed run gives exactly the same scores.
"""
import json
import os
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import config
from core.comparator import Comparison, compare, rank
from core.engine import run_wave
from core.hospital import HospitalMap
from core.metrics import WaveMetrics, compute
from core.patient import Patient
from core.player_log import replay
from core.schedulers import Decision, PlayerChoice, all_schedulers
from core.scoring import Score, wave_score
from core.wave_gen import generate_wave


@dataclass
class WaveRecord:
    wave: int
    mode: str                 # config.MODE_WATCH or config.MODE_PLAY
    algorithm: str            # the chosen algorithm, or "You" in Mode 2
    preemptive: bool          # decides the optimal: SRTF if True, SJF if False
    player: WaveMetrics
    comparison: Comparison
    score: Score
    decisions: List[Decision] = field(default_factory=list)   # Mode 2 player log

    @property
    def optimal(self) -> WaveMetrics:
        return self.comparison.optimal(self.preemptive)

    @property
    def healed(self) -> int:
        return sum(1 for p in self.player.patients if not p.died)


@dataclass
class Totals:
    """One algorithm (or the player) over every patient of the run."""
    algorithm: str
    avg_waiting: float
    avg_turnaround: float
    avg_response: float
    deaths: int


def totals(name: str, metrics: List[WaveMetrics]) -> Totals:
    pts = [p for m in metrics for p in m.patients]
    n = max(1, len(pts))
    return Totals(name, sum(p.waiting for p in pts) / n, sum(p.turnaround for p in pts) / n,
                  sum(p.response for p in pts) / n, sum(p.died for p in pts))


@dataclass
class RunState:
    seed: int
    mode: str = config.MODE_WATCH
    algorithm_index: int = 0                   # last algorithm chosen on the inspect screen
    wave: int = 1
    records: List[WaveRecord] = field(default_factory=list)
    retries: int = 0                           # waves replayed with RETRY WAVE

    @classmethod
    def new(cls, seed: Optional[int] = config.RUN_SEED) -> "RunState":
        return cls(seed if seed is not None else random.randrange(1_000_000))

    @property
    def wave_seed(self) -> int:
        return self.seed * 100 + self.wave     # same run seed -> same waves

    def patients(self) -> List[Patient]:
        return generate_wave(self.wave, self.wave_seed)

    @property
    def preemption_allowed(self) -> bool:
        """Mode 2: may the player interrupt the doctor in this wave? (later waves only)"""
        return self.wave >= config.MODE2_PREEMPTION_FROM_WAVE

    @property
    def travel(self):
        """Doctor walking time between beds on the hospital map (the context-switch cost)."""
        return HospitalMap().walk_ticks

    def characters(self) -> Dict[int, str]:
        """Which bed art each patient of this wave uses (no repeats in a wave)."""
        rng = random.Random(self.wave_seed)
        chosen = rng.sample(config.CHARACTERS, config.WAVE_SIZE)
        return {i + 1: c for i, c in enumerate(chosen)}

    def record(self, player: WaveMetrics, algorithm: str, preemptive: bool,
               decisions: List[Decision] = ()) -> WaveRecord:
        """Score the finished wave against the optimal run on the same patients."""
        comparison = compare(self.patients(), travel=self.travel)
        rec = WaveRecord(self.wave, self.mode, algorithm, preemptive, player, comparison,
                         wave_score(player, comparison.optimal(preemptive)), list(decisions))
        self.records.append(rec)
        return rec

    def retry_wave(self) -> None:
        """Forget the last attempt at this wave; it is played again with the same seed."""
        self.records.pop()
        self.retries += 1

    def outcome(self, left: bool = False) -> Optional[str]:
        """How the run ends: "victory" once every wave is done (nobody loses),
        "left" if the player leaves before that, None while the run goes on."""
        if len(self.records) >= config.TOTAL_WAVES:
            return "victory"
        return "left" if left else None

    @property
    def is_last_wave(self) -> bool:
        return self.wave >= config.TOTAL_WAVES

    def next_wave(self) -> None:
        self.wave += 1

    @property
    def total_score(self) -> float:
        return round(sum(r.score.total for r in self.records), 1)

    @property
    def total_deaths(self) -> int:
        return sum(r.player.deaths for r in self.records)

    @property
    def total_healed(self) -> int:
        return sum(r.healed for r in self.records)

    @property
    def total_stars(self) -> int:
        return sum(r.score.stars for r in self.records)

    def wave_scores(self) -> List[tuple]:
        """(wave, score, stars) for every finished wave."""
        return [(r.wave, r.score.total, r.score.stars) for r in self.records]

    def best_wave(self) -> Optional[WaveRecord]:
        return max(self.records, key=lambda r: r.score.total, default=None)

    # ------------------------------------------------------------ save file
    def to_dict(self) -> dict:
        return {"seed": self.seed, "mode": self.mode, "algorithm_index": self.algorithm_index,
                "retries": self.retries,
                "waves": [{"wave": r.wave, "mode": r.mode, "algorithm": r.algorithm,
                           "preemptive": r.preemptive, "decisions": [list(d) for d in r.decisions]}
                          for r in self.records]}

    @classmethod
    def from_dict(cls, data: dict) -> "RunState":
        run = cls(data["seed"], data["mode"], data["algorithm_index"], retries=data["retries"])
        for w in data["waves"]:
            run.wave, run.mode = w["wave"], w["mode"]
            decisions = [Decision(*d) for d in w["decisions"]]
            if w["mode"] == config.MODE_PLAY:          # rebuild the player's run from the log
                result = replay(run.patients(), decisions, travel=run.travel)
            else:                                       # Mode 1: run the algorithm again
                sched = next(s for s in all_schedulers() if s.name == w["algorithm"])
                result = run_wave(run.patients(), sched, travel=run.travel)
            run.record(compute(result), w["algorithm"], w["preemptive"], decisions)
        run.mode = data["mode"]
        run.wave = min(len(run.records) + 1, config.TOTAL_WAVES)
        return run


    def final_ranking(self) -> List[Totals]:
        """Every algorithm over all waves of the run, most efficient first."""
        names = [s for s in self.records[0].comparison.results] if self.records else []
        return rank([totals(n, [r.comparison.results[n] for r in self.records]) for n in names])

    def player_totals(self) -> Totals:
        return totals("You", [r.player for r in self.records])


def save_run(run: RunState, path: Optional[str] = None) -> bool:
    """Save the run; False if the folder is read-only (the game goes on, unsaved)."""
    try:
        with open(path or config.SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(run.to_dict(), f, indent=1)
        return True
    except OSError:
        return False


def load_run(path: Optional[str] = None) -> Optional[RunState]:
    """The saved run, or None if there is none (or it cannot be read)."""
    try:
        with open(path or config.SAVE_FILE, encoding="utf-8") as f:
            return RunState.from_dict(json.load(f))
    except (OSError, ValueError, KeyError, StopIteration, TypeError):
        return None


def delete_save(path: Optional[str] = None) -> None:
    path = path or config.SAVE_FILE
    try:
        os.remove(path)
    except OSError:          # no save, or a read-only folder
        pass
