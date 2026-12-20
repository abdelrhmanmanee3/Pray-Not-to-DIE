"""SETTINGS: volume sliders, mute, fullscreen and the Mode 2 hint, saved in settings.json at once.
Opened from the menu (and the pause menu); closing returns to that screen."""
import pygame

import config
from game import ui
from game.states.base import State
from game.states.inspect import dark_backdrop

L = config.LAYOUT["settings"]

# (settings key, label, kind): sliders go 0..1, toggles are on/off
ROWS = [("master", "MASTER VOLUME", "slider"), ("music", "MUSIC", "slider"),
        ("effects", "EFFECTS", "slider"), ("muted", "MUTE  [M]", "toggle"),
        ("fullscreen", "FULLSCREEN  [F11]", "toggle"), ("hint", "MODE 2 HINT  [H]", "toggle")]


class SettingsState(State):
    def __init__(self, app, back=None, **kwargs):
        super().__init__(app)
        self.back = back                    # (state object, state name) to return to
        self.bg = dark_backdrop(self.assets)
        self.rows = list(ROWS)
        self.selected = 0
        self.dragging = None                # key of the slider being dragged
        self.back_rect = pygame.Rect(L["back"])
        self.t = 0.0

    # ------------------------------------------------------------ geometry
    def row_y(self, i):
        return L["row_origin"][1] + i * L["row_step"]

    def control_rect(self, i):
        x0 = L["row_origin"][0] + L["label_w"]
        dx, dy, w, h = L["slider"]
        if self.rows[i][2] == "toggle":
            return pygame.Rect(x0, self.row_y(i) + 2, 200, 56)
        return pygame.Rect(x0 + dx - L["label_w"] + 10, self.row_y(i) + dy, w, h)

    # ------------------------------------------------------------ input
    def close(self):
        self.app.go_back(self.back)

    def set(self, key, value):
        if isinstance(value, float):
            value = round(min(1.0, max(0.0, value)), 2)
        self.app.set_setting(key, value)
        if key == "effects":
            self.app.audio.play("click")       # hear the new effects volume

    def toggle(self, i):
        key, _, kind = self.rows[i]
        if key == "fullscreen":
            self.app.toggle_fullscreen()           # also saves the setting
        elif kind == "toggle":
            self.set(key, not self.app.settings[key])

    def slide_to(self, i, x):
        r = self.control_rect(i)
        self.set(self.rows[i][0], (x - r.x) / r.w)

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                self.close()
            elif event.key == pygame.K_UP:
                self.selected = (self.selected - 1) % len(self.rows)
            elif event.key == pygame.K_DOWN:
                self.selected = (self.selected + 1) % len(self.rows)
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                key, _, kind = self.rows[self.selected]
                if kind == "slider":
                    step = config.VOLUME_STEP * (1 if event.key == pygame.K_RIGHT else -1)
                    self.set(key, self.app.settings[key] + step)
                else:
                    self.toggle(self.selected)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.toggle(self.selected)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.back_rect.collidepoint(event.pos):
                self.close()
                return
            for i, (key, _, kind) in enumerate(self.rows):
                if self.control_rect(i).inflate(20, 30).collidepoint(event.pos):
                    self.selected = i
                    if kind == "slider":
                        self.dragging = i
                        self.slide_to(i, event.pos[0])
                    else:
                        self.toggle(i)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = None
        elif event.type == pygame.MOUSEMOTION and self.dragging is not None:
            self.slide_to(self.dragging, event.pos[0])

    def update(self, dt):
        self.t += dt

    # ------------------------------------------------------------ drawing
    def draw(self, surf):
        a = self.assets
        surf.blit(self.bg, (0, 0))
        ui.glow_text(surf, a, "SETTINGS", 64, L["title"], anchor="midtop")
        panel = pygame.Rect(L["panel"])
        panel.h = self.row_y(len(self.rows)) - panel.y + 40
        ui.wood(surf, panel)
        mouse = self.app.mouse_pos()
        for i, (key, label, kind) in enumerate(self.rows):
            y = self.row_y(i)
            if i == self.selected:
                pygame.draw.rect(surf, (90, 64, 40), (panel.x + 20, y - 8, panel.w - 40, 76), border_radius=8)
            ui.glow_text(surf, a, label, 32, (L["row_origin"][0], y + 8))
            r = self.control_rect(i)
            value = self.app.settings[key]
            if kind == "slider":
                ui.clickable(r)
                pygame.draw.rect(surf, (20, 16, 14), r, border_radius=12)
                fill = r.copy()
                fill.w = round(r.w * value)
                pygame.draw.rect(surf, config.C_GREEN, fill, border_radius=12)
                pygame.draw.rect(surf, config.C_IRON_LIGHT, r, 2, border_radius=12)
                pygame.draw.circle(surf, config.C_CREAM, (r.x + fill.w, r.centery), 18)
                pygame.draw.circle(surf, config.C_WOOD_DARK, (r.x + fill.w, r.centery), 18, 3)
                ui.text(surf, a, f"{round(value * 100)}%", 28, (r.right + 30, r.centery), config.C_CREAM,
                        anchor="midleft")
            else:
                ui.signboard(surf, a, r, "ON" if value else "OFF", 30, hover=r.collidepoint(mouse),
                             selected=bool(value), chains=False)
        ui.text(surf, a, "Arrows: choose and change   Enter: toggle   Esc: back", 24,
                (960, panel.bottom + 24), config.C_GREY, anchor="midtop")
        ui.button(surf, a, self.back_rect, "BACK  [ESC]", mouse, self.t, green=True)
