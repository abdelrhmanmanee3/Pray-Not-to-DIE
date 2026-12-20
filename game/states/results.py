"""Results after each wave: your averages vs the optimal run on the same
patients, the score with its deductions, stars, and both Gantt charts."""
import pygame

import config
from core.run import save_run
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
        self.buttons = {"menu": pygame.Rect(L["menu"]), "retry": pygame.Rect(L["retry"]),
                        "next": pygame.Rect(L["next"])}
        self.t = 0.0

    def press(self, name):
        if name == "next":
            self.app.change("WAVE_SUMMARY")
        elif name == "retry":
            self.app.run.retry_wave()           # forget this attempt; same wave, same seed
            save_run(self.app.run)
            self.app.change("SIM")
        elif name == "menu":                    # leaving: GAME_OVER, or VICTORY if this was the last wave
            self.app.change("VICTORY" if self.app.run.outcome(left=True) == "victory" else "GAME_OVER")

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            keys = {pygame.K_RETURN: "next", pygame.K_SPACE: "next", pygame.K_r: "retry", pygame.K_ESCAPE: "menu"}
            if event.key in keys:
                self.press(keys[event.key])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for name, rect in self.buttons.items():
                if rect.collidepoint(event.pos):
                    self.press(name)

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        a, rec = self.assets, self.rec
        surf.blit(self.bg, (0, 0))
        who = "YOU" if rec.mode == config.MODE_PLAY else rec.algorithm
        ui.glow_text(surf, a, f"WAVE {rec.wave}/{config.TOTAL_WAVES} RESULTS", 60, L["title"], anchor="midtop")
        me, opt = rec.player, rec.optimal
        rows = [
            ("Avg waiting", f"{me.avg_waiting:.2f}", f"{opt.avg_waiting:.2f}"),
            ("Avg turnaround", f"{me.avg_turnaround:.2f}", f"{opt.avg_turnaround:.2f}"),
            ("Avg response", f"{me.avg_response:.2f}", f"{opt.avg_response:.2f}"),
            ("Deaths", str(me.deaths), str(opt.deaths)),
            (f"Starved (waited > {config.STARVATION_LIMIT})", str(me.starved), str(opt.starved)),
            ("Ignored critical", str(me.ignored_critical), str(opt.ignored_critical)),
        ]
        ui.table(surf, a, L["stats"], ["", who, f"OPTIMAL ({opt.algorithm})"], rows, [0.46, 0.25, 0.29], size=30,
                 row_h=56)

        # score panel: total, stars, then the breakdown line by line
        box = pygame.Rect(L["score"])
        ui.wood(surf, box)
        s = rec.score
        ui.glow_text(surf, a, "SCORE", 36, (box.centerx, box.y + 18), anchor="midtop")
        ui.glow_text(surf, a, f"{s.total:.0f}", 100, (box.centerx, box.y + 50), anchor="midtop")
        for i in range(3):
            ui.star(surf, (box.centerx - 90 + i * 90, box.y + 196), 30, i < s.stars)
        lines = [(f"Base   100 x {opt.avg_waiting:.2f} / {me.avg_waiting:.2f} (max 100)", f"{s.base:.1f}",
                  config.C_CREAM)]
        for d in s.deductions:
            lines.append((f"{d.label}   {d.count} beyond optimal", f"-{d.points:.0f}" if d.points else "0",
                          config.C_RED if d.points else config.C_GREY))
        lines.append(("Final", f"{s.total:.1f}", config.C_GLOW))
        lx, rx = box.x + 60, box.right - 60
        y = box.y + 236
        for i, (label, value, color) in enumerate(lines):
            if i == len(lines) - 1:                     # a rule above the final line
                y += 8
                pygame.draw.line(surf, config.C_IRON_LIGHT, (lx, y - 5), (rx, y - 5), 2)
            ui.text(surf, a, label, 26, (lx, y), color)
            ui.text(surf, a, value, 26, (rx, y), color, anchor="topright")
            y += 30

        # Gantt strips on one shared time axis (walking = grey, colours = the bed plaques)
        length = max(used_length(me.timeline), used_length(opt.timeline), 1)
        ui.gantt(surf, a, L["gantt_player"], me.timeline, length, title=f"{who}  (your run)")
        ui.gantt(surf, a, L["gantt_optimal"], opt.timeline, length, title=f"{opt.algorithm}  (optimal)")
        mouse = self.app.mouse_pos()
        ui.button(surf, a, self.buttons["menu"], "MENU", mouse, self.t)
        ui.button(surf, a, self.buttons["retry"], "RETRY WAVE", mouse, self.t)
        ui.button(surf, a, self.buttons["next"], "NEXT  >", mouse, self.t, green=True)
