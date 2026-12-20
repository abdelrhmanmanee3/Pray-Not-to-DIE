"""Inspect screen: look at the 8 patients of the wave, pick an algorithm
(keys 1-5) and the mode (TAB), then START NOW or wait for the countdown."""
import math

import pygame

import config
from core.patient import priority_to_pips
from game import sprites, ui
from game.states.base import State

L = config.LAYOUT["inspect"]


def dark_backdrop(assets):
    """The menu art, darkened and blurred, behind the panels."""
    bg = assets.image(config.MENU_BACKGROUND, config.INTERNAL_SIZE).copy()
    small = pygame.transform.smoothscale(bg, (240, 135))
    bg = pygame.transform.smoothscale(small, config.INTERNAL_SIZE)
    bg.fill((70, 70, 95), special_flags=pygame.BLEND_RGB_MULT)
    return bg


class InspectState(State):
    def __init__(self, app, **kwargs):
        super().__init__(app)
        self.run = app.run
        self.patients = self.run.patients()
        self.characters = self.run.characters()
        self.bg = dark_backdrop(self.assets)
        self.time_left = float(config.INSPECT_SECONDS)
        self.t = 0.0
        ox, oy = L["algo_origin"]
        w, h = L["algo_size"]
        self.algo_rects = [pygame.Rect(ox + i * (w + L["algo_gap"]), oy, w, h)
                           for i in range(len(config.ALGORITHMS))]
        self.start_rect = pygame.Rect(L["start_now"])
        self.help_rect = pygame.Rect(L["help_button"])
        self.hover_algo, self.hover_time = None, 0.0    # tooltip after TOOLTIP_DELAY
        self.mode_rects = {config.MODE_WATCH: pygame.Rect(L["mode_watch"]),
                           config.MODE_PLAY: pygame.Rect(L["mode_play"])}

    # ------------------------------------------------------------ input
    def start_wave(self):
        self.app.change("SIM")

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if pygame.K_1 <= event.key <= pygame.K_5 and self.run.mode == config.MODE_WATCH:
                self.run.algorithm_index = event.key - pygame.K_1
            elif event.key == pygame.K_TAB:          # (M is the global mute key)
                self.toggle_mode()
            elif event.key == pygame.K_h:
                self.open_help()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.algo_rects):
                if r.collidepoint(event.pos) and self.run.mode == config.MODE_WATCH:
                    self.run.algorithm_index = i
            for mode, r in self.mode_rects.items():
                if r.collidepoint(event.pos):
                    self.run.mode = mode
            if self.start_rect.collidepoint(event.pos):
                self.start_wave()
            if self.help_rect.collidepoint(event.pos):
                self.open_help()

    def open_help(self):
        self.app.change("HELP", back=(self, "INSPECT"), highlight=config.WAVES[self.run.wave - 1]["teaches"])

    def toggle_mode(self):
        self.run.mode = config.MODE_PLAY if self.run.mode == config.MODE_WATCH else config.MODE_WATCH

    def update(self, dt):
        self.t += dt
        mouse = self.app.mouse_pos()
        over = next((i for i, r in enumerate(self.algo_rects) if r.collidepoint(mouse)), None)
        self.hover_time = self.hover_time + dt if over == self.hover_algo and over is not None else 0.0
        self.hover_algo = over
        before = math.ceil(self.time_left)
        self.time_left -= dt
        now = math.ceil(self.time_left)
        if now < before and 0 < now <= config.COUNTDOWN_TICKS:     # last seconds: tick
            self.app.audio.play("tick")
        if self.time_left <= 0:
            self.start_wave()

    # ------------------------------------------------------------ drawing
    def draw_header(self, surf):
        a = self.assets
        ui.wood(surf, L["header"], plank=32)
        wx, wy = L["wave"]
        r = ui.glow_text(surf, a, f"WAVE {self.run.wave}/{config.TOTAL_WAVES}", 44, (wx, wy))
        cx, cy = r.right + 30, r.centery          # red cross after the wave number
        pygame.draw.rect(surf, config.C_RED, (cx - 6, cy - 16, 12, 32))
        pygame.draw.rect(surf, config.C_RED, (cx - 16, cy - 6, 32, 12))
        sub = config.WAVES[self.run.wave - 1]["title"]
        ui.text(surf, a, sub, 28, L["wave_sub"], config.C_GREY)
        self.draw_strip(surf)
        ui.glow_text(surf, a, "INSPECT THE PATIENTS", 64, L["title"], anchor="midtop")
        ui.text(surf, a, config.WAVES[self.run.wave - 1]["hint"], 28, L["title_sub"], config.C_CREAM,
                anchor="midtop")
        self.draw_watch(surf, L["watch"])
        secs = max(0, math.ceil(self.time_left))
        color = config.C_RED if secs <= 5 else config.C_GREEN
        ui.glow_text(surf, a, f"00:{secs:02d}", 76, L["timer"], color, glow=color, anchor="topright")

    def draw_strip(self, surf):
        """Wave progress: done waves show their stars, the current one glows."""
        a = self.assets
        x0, y0, w, h, gap = L["strip"]
        done = {r.wave: r for r in self.run.records}
        for i in range(config.TOTAL_WAVES):
            wave = i + 1
            box = pygame.Rect(x0 + i * (w + gap), y0, w, h)
            current = wave == self.run.wave
            if current:
                ui.glow_rect(surf, box, config.C_GLOW, 0.8 + 0.4 * ui.pulse(self.t))
            pygame.draw.rect(surf, config.C_WOOD_DARK if wave in done or current else (40, 32, 28), box,
                             border_radius=6)
            edge = config.C_GREEN if wave in done else config.C_GLOW if current else config.C_IRON
            pygame.draw.rect(surf, edge, box, 3, border_radius=6)
            color = config.C_CREAM if wave in done or current else config.C_GREY
            ui.text(surf, a, str(wave), 34, box.center, color, anchor="center")
            if wave in done:                    # its stars under the box
                for k in range(3):
                    ui.star(surf, (box.centerx - 17 + k * 17, box.bottom + 15), 9, k < done[wave].score.stars)

    def draw_tooltip(self, surf):
        """Cheat-sheet lines of the hovered algorithm, above its sign."""
        a = self.assets
        name = config.ALGORITHMS[self.hover_algo][0]
        lines, strength, weakness = config.ALGO_HELP[name]
        rows = [(lines[0], config.C_CREAM), (lines[1], config.C_CREAM),
                ("+ " + strength, (150, 220, 130)), ("- " + weakness, (240, 130, 110))]
        imgs = [a.text(s, 22, c) for s, c in rows]
        w = max(i.get_width() for i in imgs) + 32
        h = sum(i.get_height() for i in imgs) + 24
        sign = self.algo_rects[self.hover_algo]
        box = pygame.Rect(0, 0, w, h)
        box.midbottom = (sign.centerx, sign.top - 22)
        box.clamp_ip(pygame.Rect(10, 0, 1900, 1080))
        pygame.draw.rect(surf, (24, 18, 16), box, border_radius=8)
        pygame.draw.rect(surf, config.C_GLOW, box, 2, border_radius=8)
        y = box.y + 12
        for img in imgs:
            surf.blit(img, (box.x + 16, y))
            y += img.get_height()

    def draw_watch(self, surf, center):
        x, y = center
        pygame.draw.circle(surf, (120, 90, 30), (x, y - 40), 8, 3)               # ring
        pygame.draw.circle(surf, (170, 130, 50), (x, y), 40)
        pygame.draw.circle(surf, (240, 228, 196), (x, y), 32)
        for k in range(12):
            ang = k * math.pi / 6
            pygame.draw.line(surf, config.C_INK, (x + 26 * math.sin(ang), y - 26 * math.cos(ang)),
                             (x + 30 * math.sin(ang), y - 30 * math.cos(ang)), 2)
        frac = 1 - self.time_left / config.INSPECT_SECONDS
        ang = frac * 2 * math.pi
        pygame.draw.line(surf, config.C_RED, (x, y), (x + 24 * math.sin(ang), y - 24 * math.cos(ang)), 3)
        pygame.draw.circle(surf, config.C_INK, (x, y), 4)

    def draw_progress(self, surf):
        r = pygame.Rect(L["progress"])
        pygame.draw.rect(surf, config.C_IRON, r.inflate(10, 10), border_radius=8)
        pygame.draw.rect(surf, (20, 22, 20), r, border_radius=6)
        frac = max(0.0, self.time_left / config.INSPECT_SECONDS)
        fill = r.copy()
        fill.width = int(r.width * frac)
        if fill.width > 0:
            pygame.draw.rect(surf, config.C_GREEN, fill, border_radius=6)
            pygame.draw.rect(surf, (170, 255, 190), (fill.x + 4, fill.y + 4, max(0, fill.w - 8), 5),
                             border_radius=3)

    def draw_card(self, surf, rect, p):
        a = self.assets
        ui.wood(surf, rect, plank=26, border=5)
        ui.glow_text(surf, a, f"PATIENT {p.id}", 32, (rect.x + 20, rect.y + 10))
        body = pygame.Rect(rect.x + 12, rect.y + 54, rect.w - 24, rect.h - 66)
        ui.parchment(surf, body)
        bx, by, bw, bh = L["card_bed"]
        inset = pygame.Rect(rect.x + bx, rect.y + by, bw, bh)
        pygame.draw.rect(surf, (200, 178, 136), inset, border_radius=4)
        pygame.draw.rect(surf, config.C_PARCHMENT_EDGE, inset, 2, border_radius=4)
        icon = sprites.bed_icon(a, self.characters[p.id], (bw - 16, bh - 12))
        surf.blit(icon, icon.get_rect(center=inset.center))
        lx = rect.x + L["card_label_x"]
        vx = rect.x + L["card_value_right"]
        y_at, y_bt, y_pr = (rect.y + v for v in L["card_rows"])
        for label, value, y in (("AT", p.arrival, y_at), ("BT", p.burst, y_bt)):
            ui.text(surf, a, label, 34, (lx, y + 8), config.C_INK, bold=True)
            ui.text(surf, a, str(value), 56, (vx, y), config.C_INK, anchor="topright", bold=True)
        ui.text(surf, a, "PR", 34, (lx, y_pr - 2), config.C_INK, bold=True)
        ui.gems(surf, lx + 56, y_pr + 2, priority_to_pips(p.priority), size=24, gap=7)

    def draw_algorithms(self, surf):
        a = self.assets
        mouse = self.app.mouse_pos()
        watch = self.run.mode == config.MODE_WATCH
        ui.button(surf, a, self.help_rect, "?  HOW IT WORKS  [H]", mouse, self.t, size=26)
        if watch:
            ui.glow_text(surf, a, "CHOOSE YOUR ALGORITHM", 36, L["algo_label"])
            ui.text(surf, a, "Press 1-5 or click a sign", 26, L["algo_hint"], config.C_CREAM, anchor="topright")
        else:
            ui.glow_text(surf, a, "MODE 2: YOU ARE THE SCHEDULER", 36, L["algo_label"])
            ui.text(surf, a, "Algorithms are off in Mode 2", 26, L["algo_hint"], config.C_GREY, anchor="topright")
        for i, (rect, (name, title, desc, pre)) in enumerate(zip(self.algo_rects, config.ALGORITHMS)):
            selected = watch and i == self.run.algorithm_index
            if watch:
                ui.clickable(rect)
            for cx in (rect.left + 30, rect.right - 30):          # hanging chains
                pygame.draw.line(surf, config.C_IRON_LIGHT, (cx, rect.top - 16), (cx, rect.top), 3)
            if selected:
                ui.glow_rect(surf, rect, config.C_GREEN, 1.2 + 0.6 * ui.pulse(self.t))
            elif watch and rect.collidepoint(mouse):
                ui.glow_rect(surf, rect, config.C_GLOW, 0.8)
            ui.wood(surf, rect, plank=30, border=5, rivets=False)
            num = pygame.Rect(rect.x + 16, rect.y + 16, 36, 36)
            pygame.draw.rect(surf, config.C_WOOD_DARK, num, border_radius=4)
            pygame.draw.rect(surf, config.C_IRON_LIGHT, num, 2, border_radius=4)
            ui.text(surf, a, str(i + 1), 28, num.center, config.C_CREAM, anchor="center", bold=True)
            ui.glow_text(surf, a, title, 32, (rect.x + 64, rect.y + 14))
            ui.text(surf, a, desc, 21, (rect.x + 18, rect.y + 62), config.C_CREAM)
            tag = pygame.Rect(rect.x + 24, rect.bottom - 48, rect.w - 48, 32)
            pygame.draw.rect(surf, (36, 40, 56), tag, border_radius=6)
            pygame.draw.rect(surf, config.C_IRON_LIGHT, tag, 2, border_radius=6)
            ui.text(surf, a, "PREEMPTIVE" if pre else "NON-PREEMPTIVE", 22, tag.center,
                    config.C_BLUE if pre else config.C_GREY, anchor="center", bold=True)
            if name == config.WAVES[self.run.wave - 1]["teaches"]:    # the algorithm the wave title hints at
                tag = pygame.Rect(rect.right - 150, rect.y - 12, 136, 26)
                pygame.draw.rect(surf, config.C_WOOD_DARK, tag, border_radius=5)
                pygame.draw.rect(surf, config.C_GLOW, tag, 2, border_radius=5)
                ui.text(surf, a, "THIS WAVE", 18, tag.center, config.C_GLOW, anchor="center", bold=True)
            if selected:
                pygame.draw.rect(surf, config.C_GREEN, rect, 4, border_radius=4)
                sel = pygame.Rect(0, 0, 130, 30)
                sel.midtop = (rect.centerx, rect.bottom - 6)
                pygame.draw.rect(surf, config.C_WOOD_DARK, sel, border_radius=4)
                pygame.draw.rect(surf, config.C_GREEN, sel, 2, border_radius=4)
                ui.text(surf, a, "SELECTED", 20, sel.center, config.C_CREAM, anchor="center", bold=True)
        if not watch:   # Mode 2: the player is the scheduler, the signs only explain
            row = self.algo_rects[0].union(self.algo_rects[-1]).inflate(10, 10)
            shade = pygame.Surface(row.size, pygame.SRCALPHA)
            shade.fill((10, 8, 16, 235))
            surf.blit(shade, row)
            if self.run.preemption_allowed:
                lines = ("Click a bed (or 1-8) to send the doctor there.",
                         "This wave you MAY interrupt him: compared with SRTF.")
            else:
                lines = ("Click a bed (or 1-8) to send the doctor there.",
                         "This wave you cannot interrupt him: compared with SJF.")
            for i, line in enumerate(lines):
                ui.glow_text(surf, a, line, 30, (row.centerx, row.centery - 22 + i * 44), anchor="center")

    def draw_bottom(self, surf):
        a = self.assets
        ui.wood(surf, L["bottom"], plank=34, rivets=False)
        hx, hy = L["hint"]
        ui.text(surf, a, "The wave starts automatically when the timer ends.", 24, (hx, hy), config.C_CREAM)
        ui.text(surf, a, "Priority: PR 1 = most urgent (5 gems), PR 5 = least (1 gem).", 24, (hx, hy + 32), config.C_CREAM)
        mouse = self.app.mouse_pos()
        labels = {config.MODE_WATCH: "WATCH THE DOCTOR", config.MODE_PLAY: "YOU'RE THE DOCTOR"}
        for mode, r in self.mode_rects.items():
            ui.signboard(surf, a, r, labels[mode], 28, hover=r.collidepoint(mouse),
                         selected=self.run.mode == mode, chains=False)
        ui.text(surf, a, "TAB: switch mode", 20, (self.mode_rects[config.MODE_PLAY].right + 12, hy + 46),
                config.C_GREY, anchor="midleft")
        hover = self.start_rect.collidepoint(mouse)
        ui.glow_rect(surf, self.start_rect, config.C_GREEN, 0.9 + (0.6 if hover else 0.3) * ui.pulse(self.t))
        pygame.draw.rect(surf, config.C_GREEN_DARK, self.start_rect, border_radius=8)
        pygame.draw.rect(surf, config.C_GREEN, self.start_rect, 3, border_radius=8)
        ui.glow_text(surf, a, "START NOW  >", 36, self.start_rect.center, anchor="center",
                     glow=config.C_GREEN)

    def draw(self, surf):
        surf.blit(self.bg, (0, 0))
        self.draw_header(surf)
        self.draw_progress(surf)
        ox, oy = L["card_origin"]
        cw, ch = L["card_size"]
        gx, gy = L["card_gap"]
        for i, p in enumerate(self.patients):
            self.draw_card(surf, pygame.Rect(ox + (i % 4) * (cw + gx), oy + (i // 4) * (ch + gy), cw, ch), p)
        self.draw_algorithms(surf)
        self.draw_bottom(surf)
        if config.FX["tooltips"] and self.hover_algo is not None and self.hover_time >= config.TOOLTIP_DELAY:
            self.draw_tooltip(surf)
