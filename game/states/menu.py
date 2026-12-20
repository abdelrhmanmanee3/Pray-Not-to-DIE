"""Main menu: the baked illustration with invisible click zones over its
START GAME and EXIT signs, a hover glow, a fade-in, drifting fog, a rare bat
and a living Reaper (breathing shadow, robe smoke, glowing eyes)."""
import math
import random

import pygame

import config
from core.run import load_run
from game import ui
from game.effects import MenuReaper
from game.states.base import State


def make_fog_puff(w, h):
    """A soft white ellipse that fades out towards its edge."""
    puff = pygame.Surface((w, h), pygame.SRCALPHA)
    steps = 14
    for i in range(steps):
        k = i / steps
        rect = pygame.Rect(0, 0, int(w * (1 - k)), int(h * (1 - k)))
        rect.center = (w // 2, h // 2)
        pygame.draw.ellipse(puff, (210, 215, 230, 6), rect)
    return puff


class MenuState(State):
    def __init__(self, app, **kwargs):
        super().__init__(app)
        L = config.LAYOUT["menu"]
        self.bg = self.assets.image(config.MENU_BACKGROUND, config.INTERNAL_SIZE)
        self.zones = {"start": pygame.Rect(L["start"]), "exit": pygame.Rect(L["exit"]),
                      "settings": pygame.Rect(L["settings"])}
        self.saved = load_run()                    # a run left unfinished last time, if any
        if self.saved:
            self.zones["continue"] = pygame.Rect(L["continue"])
        self.t = 0.0
        self.rng = random.Random()
        band = pygame.Rect(L["fog_band"])
        self.puff = make_fog_puff(760, 240)
        self.fog = [[self.rng.uniform(-760, 1920), self.rng.uniform(band.top, band.bottom - 240),
                     self.rng.uniform(12, 30)] for _ in range(config.FOG_LAYERS)]
        self.bat = None
        self.next_bat = self.rng.uniform(*config.BAT_INTERVAL) / 2
        self.fade = pygame.Surface(config.INTERNAL_SIZE)
        self.reaper = MenuReaper(self.rng)

    def hovered(self):
        pos = self.app.mouse_pos()
        for name, rect in self.zones.items():
            if rect.collidepoint(pos):
                return name
        return None

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.saved and self.zones["continue"].collidepoint(event.pos):
                self.app.resume_run(self.saved)
            elif self.zones["start"].collidepoint(event.pos):
                self.app.start_run()
            elif self.zones["exit"].collidepoint(event.pos):
                self.app.quit()
            elif self.zones["settings"].collidepoint(event.pos):
                self.app.change("SETTINGS", back=(self, "MENU"))

    def update(self, dt):
        self.t += dt
        self.reaper.update(dt, self.app.mouse_pos(), self.hovered())
        for f in self.fog:
            f[0] += f[2] * dt
            if f[0] > 1920:
                f[0] = -self.puff.get_width()
        self.next_bat -= dt
        if self.bat is None and self.next_bat <= 0:
            lo, hi = config.LAYOUT["menu"]["bat_band"]
            going_right = self.rng.random() < 0.5
            self.bat = {"x": -60.0 if going_right else 1980.0, "y": self.rng.uniform(lo, hi),
                        "vx": 260.0 if going_right else -260.0, "t": 0.0}
        if self.bat:
            self.bat["x"] += self.bat["vx"] * dt
            self.bat["t"] += dt
            if not -80 <= self.bat["x"] <= 2000:
                self.bat = None
                self.next_bat = self.rng.uniform(*config.BAT_INTERVAL)

    def draw_bat(self, surf):
        b = self.bat
        x, y = b["x"], b["y"] + 18 * math.sin(b["t"] * 3)
        flap = math.sin(b["t"] * 18)            # wings up and down
        tip = 22 * flap
        body = (18, 12, 24)
        pygame.draw.polygon(surf, body, [(x, y), (x - 30, y - tip), (x - 18, y + 4), (x - 10, y + 2)])
        pygame.draw.polygon(surf, body, [(x, y), (x + 30, y - tip), (x + 18, y + 4), (x + 10, y + 2)])
        pygame.draw.ellipse(surf, body, (x - 6, y - 5, 12, 12))

    def draw(self, surf):
        surf.blit(self.bg, (0, 0))
        if config.FX["menu_reaper"]:
            self.reaper.draw_shadow(surf)
        if config.FX["menu_fog"]:
            for x, y, _ in self.fog:
                surf.blit(self.puff, (x, y))
        if config.FX["menu_reaper"]:
            self.reaper.draw_eyes(surf)              # over the fog: his eyes cut through it
        if self.bat and config.FX["menu_bats"]:
            self.draw_bat(surf)
        name = self.hovered()
        ui.clickable(self.zones["start"])
        ui.clickable(self.zones["exit"])
        ui.signboard(surf, self.assets, self.zones["settings"], "SETTINGS", 34, hover=name == "settings")
        if self.saved:                              # code-drawn: the art has no CONTINUE sign
            done = len(self.saved.records)
            ui.signboard(surf, self.assets, self.zones["continue"], f"CONTINUE  (WAVE {self.saved.wave})", 34,
                         hover=name == "continue", chains=True)
            ui.text(surf, self.assets, f"{done} of {config.TOTAL_WAVES} waves done", 22,
                    (self.zones["continue"].centerx, self.zones["continue"].bottom + 8), config.C_CREAM,
                    anchor="midtop")
        if name and name not in ("continue", "settings"):
            rect = self.zones[name]
            ui.glow_rect(surf, rect, config.C_GLOW, 1.6 + 0.8 * ui.pulse(self.t), width=20)
            surf.fill((40, 30, 10), rect, special_flags=pygame.BLEND_RGB_ADD)
        if self.t < config.MENU_FADE_SECONDS:     # fade in from black
            self.fade.set_alpha(int(255 * (1 - self.t / config.MENU_FADE_SECONDS)))
            surf.blit(self.fade, (0, 0))
