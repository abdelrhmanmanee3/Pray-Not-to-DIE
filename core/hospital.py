"""The hospital map as a graph (pure logic, no pygame).

Waypoints and walkable links come from config.LAYOUT["map"], in map-image
pixels. The engine uses this to know how long the doctor walks between beds;
the SIM screen uses the same paths to animate the walk.
"""
import heapq
import math
from typing import Dict, List, Tuple

import config

Point = Tuple[float, float]


class HospitalMap:
    def __init__(self, layout: dict = None):
        self.layout = layout or config.LAYOUT["map"]
        self.points: Dict[str, Point] = dict(self.layout["waypoints"])
        self.neighbours: Dict[str, List[str]] = {name: [] for name in self.points}
        for a, b in self.layout["links"]:
            if a not in self.points or b not in self.points:
                raise ValueError(f"link {a}-{b} uses an unknown waypoint")
            self.neighbours[a].append(b)
            self.neighbours[b].append(a)

    def distance(self, a: str, b: str) -> float:
        (x1, y1), (x2, y2) = self.points[a], self.points[b]
        return math.hypot(x2 - x1, y2 - y1)

    def shortest_path(self, start: str, goal: str) -> List[str]:
        """Waypoint names from start to goal (Dijkstra)."""
        best = {start: 0.0}
        came_from = {}
        queue = [(0.0, start)]
        while queue:
            d, node = heapq.heappop(queue)
            if node == goal:
                break
            if d > best[node]:
                continue
            for nxt in self.neighbours[node]:
                nd = d + self.distance(node, nxt)
                if nd < best.get(nxt, math.inf):
                    best[nxt] = nd
                    came_from[nxt] = node
                    heapq.heappush(queue, (nd, nxt))
        if goal not in best:
            raise ValueError(f"no walkable path from {start} to {goal}")
        path = [goal]
        while path[-1] != start:
            path.append(came_from[path[-1]])
        return path[::-1]

    def path_points(self, start: str, goal: str) -> List[Point]:
        return [self.points[n] for n in self.shortest_path(start, goal)]

    def path_length(self, start: str, goal: str) -> float:
        names = self.shortest_path(start, goal)
        return sum(self.distance(a, b) for a, b in zip(names, names[1:]))

    def bed_node(self, bed: int) -> str:
        return self.layout["beds"][bed]["node"]

    def doctor_node(self, patient_id) -> str:
        """Where the doctor stands for a patient (patient i lies in bed i); None = his desk."""
        return self.layout["desk"] if patient_id is None else self.bed_node(patient_id)

    def walk_ticks(self, from_id, to_id) -> int:
        """Context-switch cost: ticks the doctor needs to walk from one patient's
        bed (or the desk) to another's, at config.DOCTOR_SPEED map pixels per tick."""
        length = self.path_length(self.doctor_node(from_id), self.doctor_node(to_id))
        return max(1, math.ceil(length / config.DOCTOR_SPEED))

    def all_connected(self) -> bool:
        seen, todo = set(), [next(iter(self.points))]
        while todo:
            n = todo.pop()
            if n not in seen:
                seen.add(n)
                todo.extend(self.neighbours[n])
        return len(seen) == len(self.points)
