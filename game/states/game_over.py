"""GAME_OVER: the player left the run before the last wave. (Nobody loses by
dying - user decision - so leaving is the only way a run ends early.)
Shows why the run ended, the score so far and the best wave; RETRY starts the
same run again from wave 1 (same seed, same patients), MENU goes back."""
import pygame

import config
from core.run import delete_save
from game import ui
from game.states.base import State
from game.states.inspect import dark_backdrop

L = config.LAYOUT["game_over"]


class GameOverState(State):
    def __init__(self, app, **kwargs):
        super().__init__(app)
        self.run = app.run
        self.left_at = self.run.wave
        delete_save()                           # a run that was left cannot be continued
        self.bg = dark_backdrop(self.assets)
        self.retry_rect = pygame.Rect(L["retry"])
        self.menu_rect = pygame.Rect(L["menu"])
        self.t = 0.0

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.retry_rect.collidepoint(event.pos):
                self.app.start_run(self.run.seed)
            elif self.menu_rect.collidepoint(event.pos):
                self.app.change("MENU")

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        a, run = self.assets, self.run
        surf.blit(self.bg, (0, 0))
        ui.glow_text(surf, a, "GAME OVER", 110, L["title"], config.C_RED, glow=config.C_RED, anchor="midtop")
        box = pygame.Rect(L["panel"])
        ui.wood(surf, box)
        x, y = box.centerx, box.y + 40
        title = config.WAVES[self.left_at - 1]["title"]
        ui.glow_text(surf, a, f"You left the run during wave {self.left_at}: {title}", 38, (x, y), anchor="midtop")
        y += 90
        lines = [("Waves finished", f"{len(run.records)} / {config.TOTAL_WAVES}"),
                 ("Score so far", f"{run.total_score:.0f}"),
                 ("Patients saved", str(run.total_healed)),
                 ("Patients lost", str(run.total_deaths))]
        best = run.best_wave()
        lines.append(("Best wave", f"{best.wave}: {config.WAVES[best.wave - 1]['title']}  ({best.score.total:.0f})"
                      if best else "-"))
        for label, value in lines:
            ui.text(surf, a, label, 32, (box.x + 90, y), config.C_GREY)
            ui.text(surf, a, value, 32, (box.right - 90, y), config.C_CREAM, anchor="topright")
            y += 56
        mouse = self.app.mouse_pos()
        ui.button(surf, a, self.retry_rect, "RETRY RUN", mouse, self.t, green=True)
        ui.button(surf, a, self.menu_rect, "MENU", mouse, self.t)
