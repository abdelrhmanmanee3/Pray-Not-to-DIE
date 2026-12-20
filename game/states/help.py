"""HOW IT WORKS: one card per algorithm (2-line description, preemptive or not,
strength, weakness) and a mini Gantt of the same tiny example under each one,
computed by the real engine. Opened from the inspect and results screens;
closing returns to that screen exactly as it was (the inspect timer waits)."""
import pygame

import config
from core.comparator import example_charts
from game import ui
from game.states.base import State
from game.states.inspect import dark_backdrop
from game.states.results import used_length

L = config.LAYOUT["help"]


class HelpState(State):
    def __init__(self, app, back=None, highlight=None, **kwargs):
        super().__init__(app)
        self.back = back                    # (state object, state name) to return to
        self.highlight = highlight          # algorithm the current wave hints at
        self.bg = dark_backdrop(self.assets)
        self.charts = example_charts(config.CHEATSHEET_EXAMPLE)
        self.length = max(used_length(t) for t in self.charts.values())
        self.back_rect = pygame.Rect(L["back"])
        self.t = 0.0

    def close(self):
        self.app.fade_from = self.app.screen.copy()
        self.app.fade_left = config.FADE_SECONDS
        self.app.state, self.app.state_name = self.back

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_h, pygame.K_RETURN):
            self.close()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.back_rect.collidepoint(event.pos):
            self.close()

    def update(self, dt):
        self.t += dt

    def card_rect(self, i):
        ox, oy = L["origin"]
        w, h = L["card"]
        gx, gy = L["gap"]
        return pygame.Rect(ox + (i % L["cols"]) * (w + gx), oy + (i // L["cols"]) * (h + gy), w, h)

    def draw_card(self, surf, rect, name, title, preemptive):
        a = self.assets
        lines, strength, weakness = config.ALGO_HELP[name]
        if name == self.highlight:
            ui.glow_rect(surf, rect, config.C_GLOW, 1.0 + 0.5 * ui.pulse(self.t))
        ui.wood(surf, rect, plank=34, rivets=False)
        ui.glow_text(surf, a, title, 34, (rect.x + 20, rect.y + 14))
        tag = pygame.Rect(rect.right - 210, rect.y + 18, 190, 30)
        pygame.draw.rect(surf, (36, 40, 56), tag, border_radius=6)
        ui.text(surf, a, "PREEMPTIVE" if preemptive else "NON-PREEMPTIVE", 20, tag.center,
                config.C_BLUE if preemptive else config.C_GREY, anchor="center", bold=True)
        y = rect.y + 64
        for line in lines:
            ui.text(surf, a, line, 24, (rect.x + 20, y), config.C_CREAM)
            y += 30
        y += 8
        ui.text(surf, a, "+ " + strength, 22, (rect.x + 20, y), (150, 220, 130))
        ui.text(surf, a, "- " + weakness, 22, (rect.x + 20, y + 30), (240, 130, 110))
        ui.gantt(surf, a, (rect.x + 20, rect.y + 250, rect.w - 40, 140), self.charts[name], self.length,
                 title="Example:", label_every=1)
        if name == self.highlight:
            ribbon = pygame.Rect(rect.right - 200, rect.y + 246, 180, 30)    # next to "Example:"
            pygame.draw.rect(surf, config.C_WOOD_DARK, ribbon, border_radius=5)
            pygame.draw.rect(surf, config.C_GLOW, ribbon, 2, border_radius=5)
            ui.text(surf, a, "THIS WAVE", 20, ribbon.center, config.C_GLOW, anchor="center", bold=True)

    def draw_example(self, surf, rect):
        """The 6th slot: the patients of the example, so the charts can be checked."""
        a = self.assets
        ui.parchment(surf, rect)
        ui.text(surf, a, "THE EXAMPLE (no walking)", 28, (rect.x + 24, rect.y + 18), config.C_INK, bold=True)
        rows = [(f"P{i + 1}", str(at), str(bt), str(pr)) for i, (at, bt, pr) in enumerate(config.CHEATSHEET_EXAMPLE)]
        ui.table(surf, a, (rect.x + 10, rect.y + 56, rect.w - 20, 260), ["", "ARRIVES", "NEEDS", "PR"], rows,
                 [0.2, 0.3, 0.27, 0.23], size=26, row_h=46)
        ui.text(surf, a, "PR 1 = most urgent.  Grey ticks: nobody treated.", 22, (rect.x + 24, rect.bottom - 70),
                config.C_INK)
        ui.text(surf, a, "In the game every switch also costs walking.", 22, (rect.x + 24, rect.bottom - 40),
                config.C_INK)

    def draw(self, surf):
        a = self.assets
        surf.blit(self.bg, (0, 0))
        ui.glow_text(surf, a, "HOW IT WORKS", 60, L["title"], anchor="midtop")
        ui.text(surf, a, "The same four patients under each algorithm", 28, L["subtitle"], config.C_CREAM,
                anchor="midtop")
        for i, (name, title, _, preemptive) in enumerate(config.ALGORITHMS):
            self.draw_card(surf, self.card_rect(i), name, title, preemptive)
        self.draw_example(surf, self.card_rect(len(config.ALGORITHMS)))
        ui.button(surf, a, self.back_rect, "BACK  [ESC]", self.app.mouse_pos(), self.t, green=True)
