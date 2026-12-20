"""Wave summary after each wave: the wave just played (title, score, stars,
patients lost, running total), every wave so far, then Continue to the next
wave, or to VICTORY after the last one."""
import pygame

import config
from core.run import save_run
from game import ui
from game.states.base import State
from game.states.inspect import dark_backdrop

L = config.LAYOUT["summary"]


class SummaryState(State):
    def __init__(self, app, **kwargs):
        super().__init__(app)
        self.run = app.run
        self.rec = self.run.records[-1]
        self.bg = dark_backdrop(self.assets)
        self.next_rect = pygame.Rect(L["next"])
        self.t = 0.0

    def handle(self, event):
        go = (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.next_rect.collidepoint(event.pos)) \
            or (event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE))
        if not go:
            return
        if self.run.outcome() == "victory":
            self.app.change("VICTORY")
        else:
            self.run.next_wave()
            save_run(self.run)                 # resume here if the game is closed
            self.app.change("INSPECT")

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        a, rec, run = self.assets, self.rec, self.run
        surf.blit(self.bg, (0, 0))
        title = config.WAVES[rec.wave - 1]["title"]
        ui.glow_text(surf, a, f"WAVE {rec.wave}/{config.TOTAL_WAVES}: {title}", 64, L["title"], anchor="midtop")

        card = pygame.Rect(L["card"])           # the wave just played
        ui.wood(surf, card)
        cols = [card.x + card.w * k // 8 for k in (1, 3, 5, 7)]
        cy = card.y + 40
        for x, label in zip(cols, ("SCORE", "STARS", "PATIENTS LOST", "RUNNING TOTAL")):
            ui.text(surf, a, label, 28, (x, cy), config.C_GREY, anchor="midtop")
        vy = cy + 50
        ui.glow_text(surf, a, f"{rec.score.total:.0f}", 96, (cols[0], vy), anchor="midtop")
        for k in range(3):
            ui.star(surf, (cols[1] - 70 + k * 70, vy + 55), 30, k < rec.score.stars)
        lost_color = config.C_RED if rec.player.deaths else config.C_GREEN
        ui.glow_text(surf, a, str(rec.player.deaths), 96, (cols[2], vy), lost_color, glow=lost_color, anchor="midtop")
        ui.glow_text(surf, a, f"{run.total_score:.0f}", 96, (cols[3], vy), anchor="midtop")
        ui.text(surf, a, f"of {config.SCORE_MAX * len(run.records)} so far", 24, (cols[3], vy + 110),
                config.C_CREAM, anchor="midtop")

        rows = []                               # every wave so far
        for r in run.records:
            who = "You (Mode 2)" if r.mode == config.MODE_PLAY else r.algorithm
            rows.append((str(r.wave), config.WAVES[r.wave - 1]["title"], who, f"{r.player.avg_waiting:.2f}",
                         str(r.player.deaths), f"{r.score.total:.0f}", ""))
        widths = [0.07, 0.22, 0.22, 0.12, 0.1, 0.1, 0.17]
        row_h = 62
        ui.table(surf, a, L["table"], ["WAVE", "TITLE", "DOCTOR", "AVG WT", "LOST", "SCORE", "STARS"],
                 rows, widths, size=30, row_h=row_h)
        t = pygame.Rect(L["table"])            # stars drawn into the last column
        x = t.x + 24 + int(sum(widths[:-1]) * (t.w - 48))
        for i, r in enumerate(run.records):
            y = t.y + 18 + row_h - 6 + i * row_h + 20
            for k in range(3):
                ui.star(surf, (x + 18 + k * 40, y), 15, k < r.score.stars)
        label = "FINISH  >" if run.outcome() == "victory" else "CONTINUE  >"
        ui.button(surf, a, self.next_rect, label, self.app.mouse_pos(), self.t, green=True)
