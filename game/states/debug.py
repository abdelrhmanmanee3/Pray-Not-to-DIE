"""F2 debug screen: every animation side by side. TAB switches page.
Page 1, patients: sick (breathing loop), healing (replays), healed, dead.
Page 2, doctor: every animation in config.DOCTOR_ANIMS."""
import pygame

import config
from game import sprites, ui
from game.states.base import State

STATES = ("sick", "healing", "healed", "dead")
REPLAY = 3.0   # seconds before healing/dead restart, so they can be watched again


class DebugState(State):
    def __init__(self, app, back=None, **kwargs):
        super().__init__(app)
        self.back = back
        L = config.LAYOUT["debug"]
        self.sprites = {c: [sprites.PatientSprite(self.assets, c, L["sprite_width"], discharge=False)
                            for _ in STATES]
                        for c in config.CHARACTERS}
        for group in self.sprites.values():
            for spr, st in zip(group, STATES):
                spr.set_state(st)
        self.doctors = []
        for name in config.DOCTOR_ANIMS:
            d = sprites.DoctorSprite(self.assets)
            d.play(name)
            self.doctors.append(d)
        self.page = 0
        self.t = 0.0

    def close(self):
        if self.back:
            self.app.go_back(self.back)
        else:
            self.app.change("MENU")

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.close()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
            self.page = 1 - self.page

    def update(self, dt):
        self.t += dt
        restart = self.t >= REPLAY
        if restart:
            self.t = 0.0
        for group in self.sprites.values():
            for spr, st in zip(group, STATES):
                if restart:
                    spr.state = None
                    spr.set_state(st)
                spr.update(dt)
        for d in self.doctors:
            d.update(dt)

    def draw(self, surf):
        surf.fill(config.C_BG)
        ui.text(surf, self.assets, "DEBUG: ANIMATIONS (F2 / ESC close, TAB page)", 34, (40, 30), config.C_GLOW)
        if self.page == 1:
            self.draw_doctor_page(surf)
            return
        L = config.LAYOUT["debug"]
        ui.text(surf, self.assets, "sick = breathing loop   healing = plays once   healed = hold   dead = fade to grey",
                24, (980, 40), config.C_GREY)
        ox, oy = L["origin"]
        cw, ch = L["cell"]
        for i, c in enumerate(config.CHARACTERS):
            x = ox + (i % L["cols"]) * cw
            y = oy + (i // L["cols"]) * ch
            n = sprites.frame_count(c)
            ui.text(surf, self.assets, f"{c}  ({n} frames)", 22, (x, y), config.C_CREAM)
            for j, spr in enumerate(self.sprites[c]):
                bottom = (x + 36 + j * L["sprite_step"], y + ch - 26)
                spr.draw(surf, bottom)
                ui.text(surf, self.assets, STATES[j], 18, (bottom[0], bottom[1] + 2),
                        config.C_GREY, anchor="midtop")
        # sheets from the brief that are not in the repo yet
        missing = [cfg["file"] for cfg in config.SHEETS.values() if not self.assets.exists(cfg["file"])]
        if missing:
            ui.text(surf, self.assets, "Missing sheets (placeholder used): " + ", ".join(missing),
                    22, (40, 1052), config.C_RED)

    def draw_doctor_page(self, surf):
        L = config.LAYOUT["debug"]
        ox, oy = L["doctor_origin"]
        step_x, step_y = L["doctor_step"]
        for i, (d, name) in enumerate(zip(self.doctors, config.DOCTOR_ANIMS)):
            x = ox + (i % L["doctor_cols"]) * step_x
            y = oy + (i // L["doctor_cols"]) * step_y
            pygame.draw.ellipse(surf, (50, 46, 60), (x - 34, y - 8, 68, 16))
            d.draw(surf, (x, y))
            n = len(config.DOCTOR_ANIMS[name][0])
            ui.text(surf, self.assets, f"{name} ({n})", 22, (x, y + 10), config.C_CREAM, anchor="midtop")
