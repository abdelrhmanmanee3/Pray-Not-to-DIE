"""Wave summary: every wave of the run so far, then on to the next wave
(or to the final screen after the last one)."""
import pygame

import config
from game import ui
from game.states.base import State
from game.states.inspect import dark_backdrop

L = config.LAYOUT["summary"]


class SummaryState(State):
    def __init__(self, app, **kwargs):
        super().__init__(app)
        self.run = app.run
        self.bg = dark_backdrop(self.assets)
        self.next_rect = pygame.Rect(L["next"])
        self.t = 0.0

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.next_rect.collidepoint(event.pos):
            if self.run.is_last_wave:
                self.app.change("GAME_OVER")
            else:
                self.run.next_wave()
                self.app.change("INSPECT")

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        a = self.assets
        surf.blit(self.bg, (0, 0))
        ui.glow_text(surf, a, "WAVE SUMMARY", 64, L["title"], anchor="midtop")
        rows = []
        for r in self.run.records:
            who = "You (Mode 2)" if r.mode == config.MODE_PLAY else r.algorithm
            rows.append((f"{r.wave}/{config.TOTAL_WAVES}", who, f"{r.player.avg_waiting:.2f}",
                         f"{r.player.avg_turnaround:.2f}", str(r.player.deaths), f"{r.score.total:.0f}", ""))
        widths = [0.1, 0.3, 0.13, 0.13, 0.11, 0.11, 0.12]
        row_h = 70
        ui.table(surf, a, L["table"], ["WAVE", "DOCTOR", "AVG WT", "AVG TAT", "DEATHS", "SCORE", "STARS"],
                 rows, widths, size=34, row_h=row_h)
        t = pygame.Rect(L["table"])                 # stars drawn into the last column
        x = t.x + 24 + int(sum(widths[:-1]) * (t.w - 48))
        for i, r in enumerate(self.run.records):
            y = t.y + 18 + row_h - 6 + i * row_h + 22
            for k in range(3):
                ui.star(surf, (x + 18 + k * 40, y), 16, k < r.score.stars)
        ui.glow_text(surf, a, f"TOTAL SCORE {self.run.total_score:.0f} / {config.SCORE_MAX * len(self.run.records)}"
                     f"      PATIENTS LOST {self.run.total_deaths}", 40, L["totals"], anchor="midtop")
        label = "FINAL RESULTS  >" if self.run.is_last_wave else f"WAVE {self.run.wave + 1}  >"
        ui.button(surf, a, self.next_rect, label, self.app.mouse_pos(), self.t, green=True)
