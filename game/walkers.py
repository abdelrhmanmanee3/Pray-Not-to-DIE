"""Patients walking into the hospital (cosmetic only).

The engine says patient P arrives at tick AT: from then on P is in the ready
queue (the waiting room / their bed). The walk is only decoration around that
fact, so it must never change the schedule:

P sets off from the stone path (layout "spawn") early enough to reach their
bed exactly at AT (start = AT - walk time). Patients with AT = 0 would need to
leave before the wave starts, so the SIM screen plays a short "doors open"
intro first; `lead` says how many ticks it needs.

Patients do not walk out: the walk frames show them sick, so a healed patient
(process terminated) fades out of the bed instead (sprites.PatientSprite).
Characters with no walk frames (no folder in assets/patients_walk) simply
appear in bed at AT, as before.
Frames come from tools/split_walk_sheets.py; walking left = walking right flipped.
"""
import math

import pygame

import config
from game.sprites import Animation

DIRECTIONS = ("walk_down", "walk_right", "walk_up")
_frames_cache = {}


def walk_frames(assets, character):
    """{direction: [frames]} for one character, or None if it has no walk frames."""
    if character not in _frames_cache:
        frames = {}
        for d in DIRECTIONS:
            row, n = [], 1
            while True:
                rel = f"{config.PATIENT_WALK_DIR}/{character}/{d}_{n}.png"
                surf = assets.load_raw(rel) if assets.exists(rel) else None   # frames count up from 1
                if surf is None:
                    break
                row.append(surf)
                n += 1
            if row:
                frames[d] = row
        # a direction with no frames borrows another so a half-cut sheet never crashes
        if frames:
            for d in DIRECTIONS:
                frames.setdefault(d, next(iter(frames.values())))
        _frames_cache[character] = frames or None
    return _frames_cache[character]


class Walk:
    """A path on screen walked between two sim times (ticks)."""

    def __init__(self, points, start, end):
        self.points = points
        self.start, self.end = start, end
        self.lengths = [(q - p).length() for p, q in zip(points, points[1:])]

    def place(self, t):
        """(feet position, heading) at time t; heading is the current segment's direction."""
        k = 0.0 if self.end <= self.start else (t - self.start) / (self.end - self.start)
        dist = sum(self.lengths) * max(0.0, min(1.0, k))
        for (p, q), seg in zip(zip(self.points, self.points[1:]), self.lengths):
            if dist <= seg and seg > 0:
                return p + (q - p) * (dist / seg), q - p
            dist -= seg
        last = self.points[-1]
        return last, last - self.points[-2] if len(self.points) > 1 else pygame.Vector2(0, 1)


class PatientWalker:
    def __init__(self, patient, frames, arrive):
        self.patient = patient
        self.anims = {d: Animation(f, config.PATIENT_WALK_CYCLE, loop=True) for d, f in frames.items()}
        self.arrive = arrive

    def walk_at(self, t):
        return self.arrive if self.arrive.start <= t < self.arrive.end else None

    def draw(self, surf, walk, t):
        pos, heading = walk.place(t)
        if abs(heading.x) > abs(heading.y):
            name, flip = "walk_right", heading.x < 0
        else:
            name, flip = ("walk_down" if heading.y > 0 else "walk_up"), False
        seconds = (t - walk.start) * config.SECONDS_PER_TICK      # animate in sim time: speeds up with 2x/4x
        img = self.anims[name].frame_at(seconds)
        if flip:
            img = pygame.transform.flip(img, True, False)
        bob = round(config.PATIENT_WALK_BOB * abs(math.sin(2 * math.pi * seconds / config.PATIENT_WALK_CYCLE)))
        feet = (round(pos.x), round(pos.y))
        shadow = pygame.Rect(0, 0, 30, 8)
        shadow.center = feet
        pygame.draw.ellipse(surf, (70, 55, 40), shadow)
        surf.blit(img, img.get_rect(midbottom=(feet[0], feet[1] - bob)))


class Walkers:
    """Plans and draws every patient's walks for one wave."""

    def __init__(self, map_view, assets, patients, characters):
        self.map = map_view
        self.walkers = {}
        for p in patients:
            frames = walk_frames(assets, characters[p.id])
            if frames is None:
                continue
            pts = self.path(map_view.layout["spawn"], map_view.graph.bed_node(p.id), p.id)
            ticks = self.duration(pts)
            self.walkers[p.id] = PatientWalker(p, frames, Walk(pts, p.arrival - ticks, p.arrival))
        # ticks needed before t = 0 so that everyone arriving early can walk in
        self.lead = max([-w.arrive.start for w in self.walkers.values()] + [0.0])

    def path(self, start, goal, pid):
        """Screen points of the shortest corridor path, nudged sideways per patient
        so two patients on the same corridor don't walk exactly on top of each other."""
        g = self.map.graph
        k = pid % 3 - 1                                     # -1, 0 or +1
        dx, dy = config.PATIENT_WALK_SPREAD
        return [pygame.Vector2(self.map.to_screen(q)) + (k * dx, k * dy) for q in g.path_points(start, goal)]

    def duration(self, points):
        """Walk time in ticks, using map pixels like the doctor's walks."""
        screen_len = sum((q - p).length() for p, q in zip(points, points[1:]))
        return screen_len / self.map.sx / config.PATIENT_WALK_SPEED

    @staticmethod
    def in_bed(p, t):
        """Should the bed show patient p at time t? Not before they have walked in."""
        return t >= p.arrival

    def drawables(self, t):
        """[(feet y, walker, walk)] for everyone walking at time t (for depth sorting)."""
        out = []
        for w in self.walkers.values():
            walk = w.walk_at(t)
            if walk is not None:
                out.append((walk.place(t)[0].y, w, walk))
        return out
