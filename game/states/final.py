"""VICTORY: the end of a finished run. Nobody "loses" (user decision): after the
last wave this screen shows the total score, stars and patients saved, a short
ending line, and ranks the algorithms over every patient of the run - lowest
average waiting time first, then average turnaround, then deaths
(config.EFFICIENCY_ORDER)."""
import pygame

import config
from core.comparator import rank
from core.run import delete_save
from game import ui
from game.states.base import State
from game.states.inspect import dark_backdrop

L = config.LAYOUT["final"]


class FinalState(State):
    def __init__(self, app, **kwargs):
        super().__init__(app)
        self.run = app.run
        delete_save()                           # the run is over: nothing to continue
        self.bg = dark_backdrop(self.assets)
        self.menu_rect = pygame.Rect(L["menu"])
        self.exit_rect = pygame.Rect(L["exit"])
        self.t = 0.0
        ranking = self.run.final_ranking()
        self.best = ranking[0]
        # the player's own row is ranked together with the five algorithms
        self.rows = rank(ranking + [self.run.player_totals()])

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.menu_rect.collidepoint(event.pos):
                self.app.change("MENU")
            elif self.exit_rect.collidepoint(event.pos):
                self.app.quit()

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        a = self.assets
        surf.blit(self.bg, (0, 0))
        run = self.run
        ui.glow_text(surf, a, "VICTORY", 80, L["title"], config.C_GREEN, glow=config.C_GREEN, anchor="midtop")
        hx, hy = L["headline"]
        saved = f"{run.total_healed} / {config.TOTAL_WAVES * config.WAVE_SIZE}"
        r = ui.glow_text(surf, a, f"SCORE {run.total_score:.0f}      STARS {run.total_stars} / "
                         f"{3 * config.TOTAL_WAVES}      PATIENTS SAVED {saved}", 36, (hx, hy), anchor="midtop")
        ending = next(line for stars, line in config.ENDING_LINES if run.total_stars >= stars)
        ui.text(surf, a, ending, 28, (hx, r.bottom + 6), config.C_CREAM, anchor="midtop")
        rows, marks = [], {}
        for i, t in enumerate(self.rows):
            name = "YOU" if t.algorithm == "You" else t.algorithm
            rows.append((str(i + 1), name, f"{t.avg_waiting:.2f}", f"{t.avg_turnaround:.2f}",
                         f"{t.avg_response:.2f}", str(t.deaths)))
            if t is self.best:
                marks[i] = (170, 220, 150)
            elif t.algorithm == "You":
                marks[i] = (240, 200, 120)
        ui.table(surf, a, L["table"], ["#", "DOCTOR", "AVG WT", "AVG TAT", "AVG RT", "DEATHS"], rows,
                 [0.07, 0.33, 0.15, 0.15, 0.15, 0.15], highlight=marks, size=32, row_h=66)
        vx, vy = L["verdict"]
        ui.glow_text(surf, a, f"MOST EFFICIENT: {self.best.algorithm}", 52, (vx, vy), config.C_GREEN,
                     glow=config.C_GREEN, anchor="midtop")
        ui.text(surf, a, "lowest average waiting time, then average turnaround, then fewest deaths", 28,
                (vx, vy + 70), config.C_CREAM, anchor="midtop")
        ui.text(surf, a, f"Patients lost: {run.total_deaths}     Retries used: {run.retries}", 30,
                (vx, vy + 112), config.C_GLOW, anchor="midtop")
        mouse = self.app.mouse_pos()
        ui.button(surf, a, self.menu_rect, "MAIN MENU", mouse, self.t)
        ui.button(surf, a, self.exit_rect, "EXIT", mouse, self.t)
