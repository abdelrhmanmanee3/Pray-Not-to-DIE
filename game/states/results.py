"""Results after each wave: the same patients run through all five algorithms
next to the player's run (best value per column highlighted), the score with
its deductions, stars, and the player's and the optimal Gantt charts."""
import pygame

import config
from core.comparator import compare_table
from core.explain import explain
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
        self.insights = explain(self.rec.player, self.rec.comparison, self.rec.optimal,
                                self.rec.mode == config.MODE_PLAY)
        self.bg = dark_backdrop(self.assets)
        won = self.rec.score.stars >= config.WAVE_WIN_MIN_STARS
        app.audio.play("wave_win" if won else "wave_fail")
        self.buttons = {"menu": pygame.Rect(L["menu"]), "retry": pygame.Rect(L["retry"]),
                        "next": pygame.Rect(L["next"]), "help": pygame.Rect(L["help"]),
                        "replay": pygame.Rect(L["replay"]), "replay_prev": pygame.Rect(L["replay_prev"]),
                        "replay_next": pygame.Rect(L["replay_next"])}
        # algorithm offered for "Replay with X": the optimal one, unless you just watched it
        names = [algo[0] for algo in config.ALGORITHMS]
        self.replay_index = names.index(self.rec.optimal.algorithm)
        if self.rec.mode == config.MODE_WATCH and self.rec.player.algorithm == self.rec.optimal.algorithm:
            self.replay_index = (self.replay_index + 1) % len(names)
        self.t = 0.0

    def press(self, name):
        if name == "next":
            self.app.change("WAVE_SUMMARY")
        elif name == "retry":
            self.app.run.retry_wave()           # forget this attempt; same wave, same seed
            save_run(self.app.run)
            self.app.change("SIM")
        elif name in ("replay_prev", "replay_next"):
            step = 1 if name == "replay_next" else -1
            self.replay_index = (self.replay_index + step) % len(config.ALGORITHMS)
        elif name == "replay":                  # watch the same wave with another algorithm (Mode 1)
            self.app.change("SIM", replay=self.replay_index, back=(self, "RESULTS"))
        elif name == "help":                    # cheat sheet; ESC there comes back here unchanged
            self.app.change("HELP", back=(self, "RESULTS"),
                            highlight=config.WAVES[self.app.run.wave - 1]["teaches"])
        elif name == "menu":                    # leaving: GAME_OVER, or VICTORY if this was the last wave
            self.app.change("VICTORY" if self.app.run.outcome(left=True) == "victory" else "GAME_OVER")

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            keys = {pygame.K_RETURN: "next", pygame.K_SPACE: "next", pygame.K_r: "retry", pygame.K_ESCAPE: "menu",
                    pygame.K_h: "help", pygame.K_LEFT: "replay_prev", pygame.K_RIGHT: "replay_next",
                    pygame.K_p: "replay"}
            if event.key in keys:
                self.press(keys[event.key])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for name, rect in self.buttons.items():
                if rect.collidepoint(event.pos):
                    self.press(name)

    def update(self, dt):
        self.t += dt

    def draw_compare(self, surf):
        """Compare all algorithms: lower is better in every column; the best value
        of each column is highlighted, the player's row is marked."""
        a, rec = self.assets, self.rec
        rows, best = compare_table(rec.comparison, rec.player, rec.mode == config.MODE_PLAY, rec.preemptive)
        titles = {name: title for name, title, _, _ in config.ALGORITHMS}
        cols = ["avg_waiting", "avg_turnaround", "avg_response", "switches", "deaths"]
        table_rows, marks, cells = [], {}, {}
        for i, r in enumerate(rows):
            label = "YOU" if r.label == "You" else titles[r.label]
            if r.is_optimal:
                label += "  (optimal)"
            m = r.metrics
            table_rows.append((label, f"{m.avg_waiting:.2f}", f"{m.avg_turnaround:.2f}", f"{m.avg_response:.2f}",
                               str(m.switches), str(m.deaths)))
            if r.is_player:
                marks[i] = (240, 200, 120)
            for c, col in enumerate(cols):
                if round(getattr(m, col), 6) == best[col]:
                    cells[(i, c + 1)] = (150, 210, 130)
        box = pygame.Rect(L["compare"])
        ui.table(surf, a, box, ["COMPARE ALL ALGORITHMS", "AVG WT", "AVG TAT", "AVG RT", "SWITCHES", "DEATHS"],
                 table_rows, [0.36, 0.12, 0.13, 0.12, 0.15, 0.12], highlight=marks, cells=cells, size=28, row_h=56)
        ui.text(surf, a, "same patients, same walking  -  green = best in column  -  yellow = your run", 20,
                (box.centerx, box.bottom - 30), config.C_PARCHMENT_EDGE, anchor="midtop")

    def draw_insights(self, surf):
        a = self.assets
        box = pygame.Rect(L["insights"])
        ui.wood(surf, box, plank=30, rivets=False)
        ui.glow_text(surf, a, "WHAT HAPPENED", 26, (box.x + 24, box.y + 12))
        lines = [i.text for i in self.insights] or ["Nothing to improve here: no algorithm did better on these patients."]
        for k, line in enumerate(lines):
            y = box.y + 50 + k * 32
            pygame.draw.circle(surf, config.C_GLOW, (box.x + 34, y + 13), 5)
            ui.text(surf, a, line, 25, (box.x + 50, y), config.C_CREAM)

    def draw(self, surf):
        a, rec = self.assets, self.rec
        surf.blit(self.bg, (0, 0))
        who = "YOU" if rec.mode == config.MODE_PLAY else rec.algorithm
        ui.glow_text(surf, a, f"WAVE {rec.wave}/{config.TOTAL_WAVES} RESULTS: {config.WAVES[rec.wave - 1]['title']}",
                     54, L["title"], anchor="midtop")
        me, opt = rec.player, rec.optimal
        self.draw_compare(surf)
        self.draw_insights(surf)

        # score panel: total, stars, then the breakdown line by line
        box = pygame.Rect(L["score"])
        ui.wood(surf, box)
        s = rec.score
        ui.glow_text(surf, a, "SCORE", 34, (box.centerx, box.y + 16), anchor="midtop")
        ui.glow_text(surf, a, f"{s.total:.0f}", 96, (box.centerx, box.y + 46), anchor="midtop")
        for i in range(3):
            ui.star(surf, (box.centerx - 80 + i * 80, box.y + 190), 28, i < s.stars)
        lines = [(f"Base  100 x {opt.avg_waiting:.2f} / {me.avg_waiting:.2f}", f"{s.base:.1f}",
                  config.C_CREAM)]
        for d in s.deductions:
            lines.append((f"{d.label}  ({d.count} beyond optimal)", f"-{d.points:.0f}" if d.points else "0",
                          config.C_RED if d.points else config.C_GREY))
        lines.append(("Final", f"{s.total:.1f}", config.C_GLOW))
        lx, rx = box.x + 60, box.right - 60
        y = box.y + 236
        for i, (label, value, color) in enumerate(lines):
            if i == len(lines) - 1:                     # a rule above the final line
                y += 8
                pygame.draw.line(surf, config.C_IRON_LIGHT, (lx, y - 5), (rx, y - 5), 2)
            ui.text(surf, a, label, 24, (lx, y), color)
            ui.text(surf, a, value, 24, (rx, y), color, anchor="topright")
            y += 30

        # Gantt strips on one shared time axis (walking = grey, colours = the bed plaques)
        length = max(used_length(me.timeline), used_length(opt.timeline), 1)
        ui.gantt(surf, a, L["gantt_player"], me.timeline, length, title=f"{who}  (your run)")
        ui.gantt(surf, a, L["gantt_optimal"], opt.timeline, length, title=f"{opt.algorithm}  (optimal)")
        mouse = self.app.mouse_pos()
        ui.button(surf, a, self.buttons["menu"], "MENU", mouse, self.t)
        ui.button(surf, a, self.buttons["help"], "HOW IT WORKS", mouse, self.t, size=30)
        title = config.ALGORITHMS[self.replay_index][1]
        ui.button(surf, a, self.buttons["replay"], f"REPLAY: {title}", mouse, self.t, size=28)
        ui.button(surf, a, self.buttons["replay_prev"], "<", mouse, self.t, size=34)
        ui.button(surf, a, self.buttons["replay_next"], ">", mouse, self.t, size=34)
        ui.button(surf, a, self.buttons["retry"], "RETRY WAVE", mouse, self.t)
        ui.button(surf, a, self.buttons["next"], "NEXT  >", mouse, self.t, green=True)
