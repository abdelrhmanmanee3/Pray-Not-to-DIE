"""Results after each wave: your averages vs the optimal run on the same
patients, the score with its deductions, stars, and both Gantt charts."""
import pygame

import config
from game import ui
from game.states.base import State
from game.states.inspect import dark_backdrop

L = config.LAYOUT["results"]


def used_length(timeline):
    """Ticks up to the last non-idle one (trailing idle time is not shown)."""
    n = len(timeline)
    while n > 0 and timeline[n - 1] is None:
        n -= 1
    return n


class ResultsState(State):
    def __init__(self, app, **kwargs):
        super().__init__(app)
        self.rec = app.run.records[-1]
        self.bg = dark_backdrop(self.assets)
        self.next_rect = pygame.Rect(L["continue"])
        self.t = 0.0

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.next_rect.collidepoint(event.pos):
            self.app.change("WAVE_SUMMARY")

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        a, rec = self.assets, self.rec
        surf.blit(self.bg, (0, 0))
        who = "YOU" if rec.mode == config.MODE_PLAY else rec.algorithm
        ui.glow_text(surf, a, f"WAVE {rec.wave}/{config.TOTAL_WAVES} RESULTS", 60, L["title"], anchor="midtop")
        opt = rec.optimal
        rows = [
            ("Avg waiting", f"{rec.player.avg_waiting:.2f}", f"{opt.avg_waiting:.2f}"),
            ("Avg turnaround", f"{rec.player.avg_turnaround:.2f}", f"{opt.avg_turnaround:.2f}"),
            ("Avg response", f"{rec.player.avg_response:.2f}", f"{opt.avg_response:.2f}"),
            ("Deaths", str(rec.player.deaths), str(opt.deaths)),
            ("Starved (waited > {})".format(config.STARVATION_THRESHOLD), str(rec.player.starved), str(opt.starved)),
        ]
        ui.table(surf, a, L["stats"], ["", who, f"OPTIMAL ({opt.algorithm})"], rows, [0.46, 0.25, 0.29], size=32,
                 row_h=66)

        # score panel
        box = pygame.Rect(L["score"])
        ui.wood(surf, box)
        s = rec.score
        ui.glow_text(surf, a, "SCORE", 40, (box.centerx, box.y + 26), anchor="midtop")
        ui.glow_text(surf, a, f"{s.total:.0f}", 130, (box.centerx, box.y + 70), anchor="midtop")
        for i in range(3):
            ui.star(surf, (box.centerx - 110 + i * 110, box.y + 250), 42, i < s.stars)
        lines = [f"100 x {opt.avg_waiting:.2f} / {rec.player.avg_waiting:.2f} (capped) = {s.base:.1f}",
                 f"- deaths beyond optimal: {s.death_deduction:.0f}",
                 f"- starvation beyond optimal: {s.starvation_deduction:.0f}"]
        for i, line in enumerate(lines):
            ui.text(surf, a, line, 28, (box.centerx, box.y + 310 + i * 36), config.C_CREAM, anchor="midtop")

        # Gantt charts on one shared time scale
        length = max(used_length(rec.player.timeline), used_length(opt.timeline), 1)
        ui.gantt(surf, a, L["gantt_player"], rec.player.timeline, length, title=f"{who}  (your run)")
        ui.gantt(surf, a, L["gantt_optimal"], opt.timeline, length, title=f"{opt.algorithm}  (optimal)")
        ui.button(surf, a, self.next_rect, "CONTINUE  >", self.app.mouse_pos(), self.t, green=True)
