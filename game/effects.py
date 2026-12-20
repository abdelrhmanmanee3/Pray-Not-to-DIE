"""Short visual effects for the SIM screen, drawn in code (no effect sheets
exist yet). Each one is `update(dt)` -> False when finished, then `draw(surf)`.
They only look at the game; they never change it."""
import math
import random

import pygame

import config


class HealFX:
    """Soft green glow and rising sparkles around a healed patient's bed."""

    def __init__(self, bed, seed=0):
        self.bed = pygame.Rect(bed)
        self.t = 0.0
        rng = random.Random(seed)
        self.sparkles = [(rng.uniform(-0.7, 0.7), rng.uniform(0.0, 0.6), rng.uniform(50, 110), rng.uniform(3, 6))
                         for _ in range(config.HEAL_SPARKLES)]       # (x offset, delay, speed, size)
        w, h = self.bed.w * 3, self.bed.h * 2
        self.glow = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(10):                                          # soft ellipse, brighter inside
            r = pygame.Rect(0, 0, w * (1 - i / 10), h * (1 - i / 10))
            r.center = (w // 2, h // 2)
            pygame.draw.ellipse(self.glow, (110, 240, 140, 12), r)

    def update(self, dt):
        self.t += dt
        return self.t < config.HEAL_FX_SECONDS

    def draw(self, surf):
        k = self.t / config.HEAL_FX_SECONDS
        fade = math.sin(math.pi * min(1.0, k))                       # in, then out
        self.glow.set_alpha(int(255 * fade))
        surf.blit(self.glow, self.glow.get_rect(center=self.bed.center))
        for dx, delay, speed, size in self.sparkles:
            age = self.t - delay
            if age <= 0:
                continue
            x = self.bed.centerx + dx * self.bed.w * 1.4
            y = self.bed.centery - age * speed                       # rise from the bed, upward
            a = max(0.0, 1 - age / (config.HEAL_FX_SECONDS - delay))
            s = size * (0.6 + 0.4 * math.sin(age * 12))              # twinkle
            col = (int(170 + 80 * a), 255, int(170 + 60 * a))
            pygame.draw.line(surf, col, (x - s, y), (x + s, y), 2)   # a small plus-shaped star
            pygame.draw.line(surf, col, (x, y - s), (x, y + s), 2)


class DeathFlicker:
    """Red at the screen edges, flickering for a moment."""
    _edge = None                                                     # built once, shared

    def __init__(self):
        self.t = 0.0
        if DeathFlicker._edge is None:
            DeathFlicker._edge = self.build_edge()

    @staticmethod
    def build_edge():
        w, h = config.INTERNAL_SIZE
        d = config.DEATH_FLICKER_DEPTH
        edge = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(d):                                           # stronger at the very edge
            a = int(235 * (1 - i / d) ** 1.5)
            pygame.draw.rect(edge, (200, 10, 10, a), (i, i, w - 2 * i, h - 2 * i), 1)
        return edge

    def update(self, dt):
        self.t += dt
        return self.t < config.DEATH_FLICKER_SECONDS

    def draw(self, surf):
        k = self.t / config.DEATH_FLICKER_SECONDS
        flick = 0.7 + 0.3 * math.sin(self.t * 40)                    # fast flicker
        self.__class__._edge.set_alpha(int(255 * (1 - k) ** 0.5 * flick))
        surf.blit(self._edge, (0, 0))


def draw_bony_hand(surf, wrist, reach, alpha=255):
    """Placeholder Reaper hand (if config.REAPER_HAND_IMAGES are missing): a dark
    sleeve and four curled bone fingers. wrist = (x, y); reach 0..1 = how far
    the fingers are stretched over the bed."""
    x, y = wrist
    layer = pygame.Surface((120, 100), pygame.SRCALPHA)
    ox, oy = 80, 34                                                  # wrist inside the layer
    robe, edge = (58, 48, 70), (20, 14, 26)
    # arm coming in from the top right, ending in a ragged cuff at the wrist
    sleeve = [(ox + 40, oy - 34), (ox + 40, oy - 12), (ox + 12, oy + 14), (ox + 6, oy + 8),
              (ox + 2, oy + 12), (ox - 2, oy + 2), (ox + 2, oy - 4), (ox - 2, oy - 10), (ox + 18, oy - 30)]
    pygame.draw.polygon(layer, robe, sleeve)
    pygame.draw.polygon(layer, edge, sleeve, 2)
    bone, dark = (232, 226, 206), (70, 60, 50)
    pygame.draw.ellipse(layer, dark, (ox - 22, oy - 12, 28, 26))     # palm (outline, then bone)
    pygame.draw.ellipse(layer, bone, (ox - 20, oy - 10, 24, 22))
    for i in range(4):                                               # fingers reach down-left, curling
        base = pygame.Vector2(ox - 16, oy - 8 + i * 6)
        ang = math.radians(195 + i * 12)
        mid = base + pygame.Vector2(math.cos(ang), -math.sin(ang)) * (14 + 10 * reach)
        bend = ang - 0.5 - 0.9 * (1 - reach)
        tip = mid + pygame.Vector2(math.cos(bend), -math.sin(bend)) * 12
        for col, w in ((dark, 6), (bone, 4)):
            pygame.draw.line(layer, col, base, mid, w)
            pygame.draw.line(layer, col, mid, tip, w - 1)
        pygame.draw.circle(layer, dark, mid, 2)
    layer = pygame.transform.scale_by(layer, config.REAPER_HAND_SCALE)
    layer.set_alpha(alpha)
    k = config.REAPER_HAND_SCALE
    surf.blit(layer, (x - ox * k, y - oy * k))


class ReaperHand:
    """Starvation made visible: the Reaper's arm reaches in from the top-right with
    the hand open, closes on the patient who died waiting, and pulls back out.
    images = (open, closed) from config.REAPER_HAND_IMAGES, or None for the
    code-drawn placeholder."""

    REACH_IN, GRAB, PULL_OUT = 0.35, 0.5, 0.62      # phase boundaries, share of the effect's time

    def __init__(self, bed, images=None):
        self.bed = pygame.Rect(bed)
        self.images = images
        self.target = (self.bed.centerx, self.bed.top + 8)          # the patient's chest
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        return self.t < config.REAPER_HAND_SECONDS

    def pose(self):
        """(how far out of reach 0..1, hand closed?, alpha) at the current time."""
        k = self.t / config.REAPER_HAND_SECONDS
        if k < self.REACH_IN:
            away = (1 - k / self.REACH_IN) ** 2                     # eases in
        elif k < self.PULL_OUT:
            away = 0.0
        else:
            away = ((k - self.PULL_OUT) / (1 - self.PULL_OUT)) ** 2  # speeds up leaving
        alpha = round(255 * min(1.0, k / 0.12, (1 - k) / 0.15))
        return away, k >= self.GRAB, max(0, alpha)

    def draw(self, surf):
        away, closed, alpha = self.pose()
        if self.images is None:
            corner = (self.bed.right + 26 - int(30 * (1 - away)), self.bed.top - 40 + int(30 * (1 - away)))
            draw_bony_hand(surf, corner, 1 - away, alpha)
            return
        img = self.images[1 if closed else 0].copy()
        img.set_alpha(alpha)
        gx, gy = config.REAPER_HAND_GRAB
        d = config.REAPER_HAND_REACH * away
        x = self.target[0] + d - gx * img.get_width()
        y = self.target[1] - d - gy * img.get_height()
        surf.blit(img, (round(x), round(y)))


class FloatText:
    """A word that rises from a bed and fades out ("Healed!", "Lost...")."""

    def __init__(self, assets, text, pos, color):
        font = assets.font(28, bold=True)
        img = font.render(text, config.FONT_ANTIALIAS, color)
        edge = font.render(text, config.FONT_ANTIALIAS, (16, 10, 10))
        # bake a 2 px dark outline once, so the word reads on any floor colour
        self.img = pygame.Surface((img.get_width() + 4, img.get_height() + 4), pygame.SRCALPHA)
        for dx in (0, 2, 4):
            for dy in (0, 2, 4):
                self.img.blit(edge, (dx, dy))
        self.img.blit(img, (2, 2))
        self.pos = pygame.Vector2(pos)
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        return self.t < config.FLOAT_TEXT_SECONDS

    def draw(self, surf):
        k = self.t / config.FLOAT_TEXT_SECONDS
        alpha = int(255 * min(1.0, 3 * (1 - k)))                     # fades over the last third
        x, y = self.pos.x, self.pos.y - config.FLOAT_TEXT_RISE * (1 - (1 - k) ** 2)
        self.img.set_alpha(alpha)
        surf.blit(self.img, self.img.get_rect(center=(x, y)))


class Shake:
    """Screen shake: an offset that jitters and dies down (applied by the screen)."""

    def __init__(self, seed=0):
        self.t = 0.0
        self.rng = random.Random(seed)

    def update(self, dt):
        self.t += dt
        return self.t < config.SHAKE_SECONDS

    def offset(self):
        amp = config.SHAKE_PX * (1 - self.t / config.SHAKE_SECONDS)
        return round(self.rng.uniform(-amp, amp)), round(self.rng.uniform(-amp, amp))

    def draw(self, surf):
        pass                                                         # the screen applies offset()


def run_health(records, wave, healed_now, lost_now):
    """Share of the run's patients so far who were NOT lost (1.0 = nobody died).
    Earlier waves come from the run's records, the current wave from the screen."""
    healed = sum(r.healed for r in records if r.wave < wave) + healed_now
    lost = sum(len(r.player.patients) - r.healed for r in records if r.wave < wave) + lost_now
    return 1.0 if healed + lost == 0 else healed / (healed + lost)


def draw_reaper_eyes(surf, box, danger, t):
    """Two glowing eyes in a dark corner: danger 0 = far away and faint,
    1 = close, big and bright. Never bigger than `box`."""
    box = pygame.Rect(box)
    shade = pygame.Surface(box.size, pygame.SRCALPHA)
    for i in range(8):                                               # soft dark patch, no hard edge
        r = shade.get_rect().inflate(-box.w * i / 9, -box.h * i / 9)
        pygame.draw.ellipse(shade, (0, 0, 0, int(14 + 14 * danger)), r)
    surf.blit(shade, box)
    gap = 16 + 34 * danger                                           # closer = eyes further apart
    r = 4 + 9 * danger
    glow_r = int(r * 3.2)
    breathe = 0.75 + 0.25 * math.sin(t * (1.5 + 3 * danger))
    alpha = int((70 + 185 * danger) * breathe)
    cx, cy = box.center
    for sx in (-1, 1):
        x = cx + sx * gap
        glow = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
        for i in range(6):
            pygame.draw.circle(glow, (110, 220, 255, alpha // 5), (glow_r, glow_r), int(glow_r * (1 - i / 6)))
        surf.blit(glow, (x - glow_r, cy - glow_r))
        pygame.draw.ellipse(surf, (190, 245, 255), (x - r, cy - r * 0.6, 2 * r, 1.2 * r))


def soft_blob(radius, color, peak_alpha, steps=16):
    """A round blob that fades from `peak_alpha` in the middle to 0 at its edge."""
    blob = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for i in range(steps):
        k = i / steps                                   # 0 = outer ring, -> 1 = centre
        a = int(peak_alpha * k * k)
        pygame.draw.circle(blob, (*color, a), (radius, radius), max(1, int(radius * (1 - k))))
    return blob


def additive_glow(radius, color):
    """Black square with a bright round falloff; blitted with BLEND_RGB_ADD it
    only ever brightens the art below (light, not paint)."""
    glow = pygame.Surface((radius * 2, radius * 2))
    for i in range(radius, 0, -1):
        k = (1 - i / radius) ** 2.2                     # sharp bright core, long faint tail
        pygame.draw.circle(glow, [int(c * k) for c in color], (radius, radius), i)
    return glow


class MenuReaper:
    """Brings the baked Reaper on the launch screen to life without new art:
    his shadow breathes, dark smoke peels off his robe, and his eyes glow,
    flare now and then and follow the mouse. Positions: LAYOUT["menu"]."""

    def __init__(self, rng):
        L = config.LAYOUT["menu"]
        R = config.MENU_REAPER
        self.rng = rng
        self.t = 0.0
        self.eyes = L["reaper_eyes"]                    # [(x, y, radius), ...]
        self.face = L["reaper_face"]                    # centre of the faint light on the skull
        self.emitters = L["reaper_smoke"]               # points along the robe's edge
        sx, sy, sw, sh = L["reaper_shadow"]
        self.shadow_rect = pygame.Rect(sx, sy, sw, sh)
        aura = soft_blob(256, (6, 2, 14), 255)
        self.shadow = pygame.transform.smoothscale(aura, (sw, sh))
        self.puffs = [soft_blob(r, R["smoke_color"], 255) for r in R["smoke_sizes"]]
        self.smoke = []                                 # [x, y, vx, vy, age, life]
        self.spawn_left = 0.0
        self.eye_glows = [additive_glow(r * R["eye_glow_scale"], R["eye_color"]) for _, _, r in self.eyes]
        self.face_glow = additive_glow(R["face_glow_radius"], R["eye_color"])
        self.flare = None                               # seconds into the current flare, or None
        self.next_flare = rng.uniform(*R["flare_every"])
        self.look = pygame.Vector2()                    # eyes' current offset towards the mouse
        self.hover = None                               # menu zone under the mouse (the app may draw first)

    def update(self, dt, mouse, hover):
        R = config.MENU_REAPER
        self.t += dt
        # Smoke: a steady trickle from random points on the robe.
        self.spawn_left -= dt
        while self.spawn_left <= 0:
            self.spawn_left += 1 / R["smoke_per_second"]
            x, y = self.rng.choice(self.emitters)
            vx = self.rng.uniform(*R["smoke_vx"])
            vy = self.rng.uniform(*R["smoke_vy"])
            self.smoke.append([x + self.rng.uniform(-14, 14), y + self.rng.uniform(-14, 14),
                               vx, vy, 0.0, self.rng.uniform(*R["smoke_life"])])
        for p in self.smoke:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= 1 - 0.3 * dt                        # slows as it spreads out
            p[4] += dt
        self.smoke = [p for p in self.smoke if p[4] < p[5]]
        # Eye flare: a sudden brightening every few seconds.
        if self.flare is None:
            self.next_flare -= dt
            if self.next_flare <= 0:
                self.flare = 0.0
        else:
            self.flare += dt
            if self.flare >= R["flare_seconds"]:
                self.flare = None
                self.next_flare = self.rng.uniform(*R["flare_every"])
        # Gaze: ease towards the mouse, at most look_px away.
        fx, fy = self.face
        want = pygame.Vector2(mouse[0] - fx, mouse[1] - fy)
        if want.length() > 0:
            want.scale_to_length(min(R["look_px"], want.length() / 40))
        self.look += (want - self.look) * min(1.0, dt * 4)
        self.hover = hover

    def brightness(self):
        R = config.MENU_REAPER
        breath = 0.5 + 0.5 * math.sin(self.t * 2 * math.pi / R["breath_seconds"])
        k = R["eye_base"] + R["eye_breath"] * breath
        if self.flare is not None:
            k += R["flare_boost"] * math.sin(math.pi * self.flare / R["flare_seconds"])
        k += R["hover_boost"].get(self.hover, 0.0)
        return k

    def draw_shadow(self, surf):
        """Under the fog: the dark aura and the smoke."""
        R = config.MENU_REAPER
        breath = 0.5 + 0.5 * math.sin(self.t * 2 * math.pi / R["breath_seconds"])
        sway = R["shadow_sway_px"] * math.sin(self.t * 2 * math.pi / R["sway_seconds"])
        self.shadow.set_alpha(int(R["shadow_alpha"][0] + (R["shadow_alpha"][1] - R["shadow_alpha"][0]) * breath))
        surf.blit(self.shadow, self.shadow_rect.move(sway, 0))
        n = len(self.puffs)
        for x, y, _, _, age, life in self.smoke:
            k = age / life
            puff = self.puffs[min(n - 1, int(k * n))]   # grows as it ages
            puff.set_alpha(int(R["smoke_alpha"] * math.sin(math.pi * k)))   # fades in, then out
            surf.blit(puff, puff.get_rect(center=(x, y)))

    def draw_eyes(self, surf):
        """Over the fog: light, added on top of the art."""
        k = self.brightness()
        lvl = max(0, min(255, int(255 * k)))
        face = self.face_glow.copy()
        face.fill((lvl // 3,) * 3, special_flags=pygame.BLEND_RGB_MULT)   # faint light on the skull
        surf.blit(face, face.get_rect(center=self.face), special_flags=pygame.BLEND_RGB_ADD)
        for (x, y, _), base in zip(self.eyes, self.eye_glows):
            glow = base.copy()
            glow.fill((lvl,) * 3, special_flags=pygame.BLEND_RGB_MULT)
            surf.blit(glow, glow.get_rect(center=(x + self.look.x, y + self.look.y)),
                      special_flags=pygame.BLEND_RGB_ADD)
