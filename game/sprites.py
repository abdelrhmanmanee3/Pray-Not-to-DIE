"""Sprite loading and animation.

- key_out():        removes the #FF00FF background with a tolerance and erodes
                    1 px around it so no pink fringe is left.
- slice_sheet():    cuts a sprite sheet by its entry in config.SHEETS.
- bed_frames():     loads one character's bed strip (numbered frame files).
- Animation:        a list of frames played as a loop or once.
- PatientSprite:    one patient in a bed with sick / healing / healed / dead states.
- DoctorSprite:     the doctor, one animation at a time (walk, examining, ...).
"""
import math

import pygame

import config

_bed_cache = {}      # (character, width) -> dict of animations' frames


# ------------------------------------------------------------------ key-out
def key_out(surf, color=config.KEY_COLOR, tolerance=config.KEY_TOLERANCE,
            erode=config.KEY_ERODE_PX):
    """Return a copy with `color` (within tolerance) made transparent."""
    keyed = pygame.mask.from_threshold(surf, color, (tolerance, tolerance, tolerance, 255))
    if keyed.count() == 0:
        return surf                          # already transparent art: nothing to do
    for _ in range(erode):                   # grow the keyed area by 1 px per pass
        grown = pygame.mask.Mask(keyed.get_size())
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                grown.draw(keyed, (dx, dy))
        keyed = grown
    out = surf.copy()
    keyed.to_surface(out, setcolor=(0, 0, 0, 0), unsetcolor=None)
    return out


# ------------------------------------------------------------------ sheets
def slice_sheet(sheet, cfg):
    """Cut a sheet into rows of frames using cfg = config.SHEETS[name].

    Defensive about AI sheets: if the configured columns/rows do not fit the
    image they are clamped, and fully empty frames at the end of a row are
    dropped (the usual off-by-one).
    """
    fw, fh = cfg["frame"]
    sx, sy = cfg.get("spacing", (0, 0))
    mx, my = cfg.get("margin", (0, 0))
    w, h = sheet.get_size()
    cols = min(cfg["cols"], (w - mx + sx) // (fw + sx))
    rows = min(cfg["rows"], (h - my + sy) // (fh + sy))
    if (cols, rows) != (cfg["cols"], cfg["rows"]):
        print(f"[sprites] {cfg['file']}: config says {cfg['cols']}x{cfg['rows']}, "
              f"image fits {cols}x{rows}")
    if cfg.get("key"):
        sheet = key_out(sheet)
    result = []
    for r in range(rows):
        row = []
        for c in range(cols):
            rect = pygame.Rect(mx + c * (fw + sx), my + r * (fh + sy), fw, fh)
            row.append(sheet.subsurface(rect).copy())
        while row and row[-1].get_bounding_rect().width == 0:
            row.pop()
        result.append(row)
    return result


# ------------------------------------------------------------------ bed strips
def frame_count(character):
    return config.BED_FRAME_COUNT_OVERRIDE.get(character, config.BED_FRAME_COUNT)


def load_bed_strip(assets, character, count=None):
    """Raw frames of one character's bed strip (the first `count` only, if
    given); placeholder if missing."""
    frames = []
    for n in range(1, (count or frame_count(character)) + 1):
        rel = f"{config.CHARACTERS_DIR}/{character}/{character}_{n}.png"
        surf = assets.load_raw(rel)
        if surf is None:
            break
        frames.append(key_out(surf))
    if not frames:
        frames = [assets.placeholder(f"{character}_1.png", (300, 800))]
    return frames


def solid_box(frame):
    """The bed itself: bounding box of the largest solid shape (no faint glow, and
    no stray slivers the AI left at the frame's edge)."""
    solid = pygame.mask.from_surface(frame, config.BED_SOLID_ALPHA).connected_component()
    rects = solid.get_bounding_rects()
    return rects[0].unionall(rects[1:]) if rects else frame.get_rect()


def bed_frames(assets, character, width):
    """All animation frames for one character, scaled so the bed covers a map
    bed `width` px wide.

    Returns {"healing": [...], "breathing": [...], "dead": Surface, "bed_height": int}.
    Every frame is cut with the sick frame's solid box (sides and bottom; the
    glow above the bed stays), so all frames line up when drawn anchored at
    their bottom-centre, and the bed fills BED_COVER x the map bed.
    """
    key = (character, width)
    if key in _bed_cache:
        return _bed_cache[key]
    raw = load_bed_strip(assets, character)
    solid = solid_box(raw[0])
    target_w = round(width * config.BED_COVER)
    scale = target_w / solid.w
    healing = []
    for f in raw:
        cut = pygame.Rect(solid.x, 0, solid.w, solid.bottom).clip(f.get_rect())
        f = f.subsurface(cut)
        healing.append(pygame.transform.smoothscale(f, (target_w, round(f.get_height() * scale))))
    bed_height = round(solid.h * scale)            # visible bed, for the label row above it
    sick = healing[0]
    # The art has no breathing strip yet: build 6 frames by gently squashing the
    # sick frame vertically (one breath in and out).
    breathing = []
    for i in range(6):
        k = 1 - config.BREATH_SQUASH * (1 - math.cos(2 * math.pi * i / 6)) / 2
        breathing.append(pygame.transform.smoothscale(sick, (target_w, round(sick.get_height() * k))))
    dead = pygame.transform.grayscale(sick)
    dead.fill((150, 150, 160), special_flags=pygame.BLEND_RGB_MULT)
    _bed_cache[key] = {"healing": healing, "breathing": breathing, "dead": dead, "bed_height": bed_height}
    return _bed_cache[key]


# ------------------------------------------------------------------ animation
class Animation:
    """Frames over time. loop=True repeats; loop=False stops on the last frame."""

    def __init__(self, frames, duration, loop=True):
        self.frames = frames
        self.duration = duration
        self.loop = loop

    def frame_at(self, t):
        n = len(self.frames)
        i = int(t / self.duration * n)
        i = i % n if self.loop else min(i, n - 1)
        return self.frames[i]

    def finished(self, t):
        return not self.loop and t >= self.duration


class PatientSprite:
    """A patient in bed. States: sick (breathing loop), healing (plays once,
    then holds healed), healed (holds, then fades out: discharged), dead (fades to grey)."""

    def __init__(self, assets, character, width, discharge=True):
        f = bed_frames(assets, character, width)
        self.character = character
        self.discharge = discharge          # False: a healed patient stays visible (debug gallery)
        self.breathing = Animation(f["breathing"], config.BREATH_PERIOD, loop=True)
        self.healing = Animation(f["healing"], config.HEAL_ANIM_SECONDS, loop=False)
        self.sick_frame = f["healing"][0]
        self.healed_frame = f["healing"][-1]
        self.dead_frame = f["dead"]
        self.bed_height = f["bed_height"]       # px from the bed's bottom to its headboard
        self.state = "sick"
        self.t = 0.0

    def set_state(self, state):
        if state != self.state:
            self.state = state
            self.t = 0.0

    def update(self, dt):
        self.t += dt
        if self.state == "healing" and self.healing.finished(self.t):
            self.set_state("healed")

    def image(self):
        if self.state == "healing":
            return self.healing.frame_at(self.t)
        if self.state == "healed":
            return self.healed_frame
        if self.state == "dead":
            return self.dead_frame
        return self.breathing.frame_at(self.t)

    def gone(self):
        """Healed and fully faded out: the bed is empty again."""
        return (self.discharge and self.state == "healed"
                and self.t >= config.HEALED_FADE_DELAY + config.HEALED_FADE_SECONDS)

    def draw(self, surf, midbottom, alpha=255):
        if self.discharge and self.state == "healed" and self.t > config.HEALED_FADE_DELAY:
            # discharged: fade out after the healing sequence (real seconds, so it always plays fully)
            k = min(1.0, (self.t - config.HEALED_FADE_DELAY) / config.HEALED_FADE_SECONDS)
            alpha = round(alpha * (1 - k))
            if alpha <= 0:
                return None
        img = self.image()
        rect = img.get_rect(midbottom=midbottom)
        if self.state == "dead" and self.t < config.DEATH_FADE_SECONDS:
            # cross-fade from the sick frame to the grey one
            k = self.t / config.DEATH_FADE_SECONDS
            sick = self.sick_frame.copy()
            sick.set_alpha(int(255 * (1 - k) * alpha / 255))
            surf.blit(sick, self.sick_frame.get_rect(midbottom=midbottom))
            img = img.copy()
            img.set_alpha(int(255 * k * alpha / 255))
        elif alpha < 255:
            img = img.copy()
            img.set_alpha(alpha)
        surf.blit(img, rect)
        return rect


def bed_icon(assets, character, box):
    """The sick frame cropped to the bed and fitted inside box (w, h) - for cards."""
    key = ("icon", character, box)
    if key not in _bed_cache:
        raw = load_bed_strip(assets, character, count=1)[0]     # only the sick frame is needed
        crop = raw.subsurface(raw.get_bounding_rect())
        s = min(box[0] / crop.get_width(), box[1] / crop.get_height())
        _bed_cache[key] = pygame.transform.smoothscale(
            crop, (round(crop.get_width() * s), round(crop.get_height() * s)))
    return _bed_cache[key]


class DoctorSprite:
    """The doctor. Frames come from config.DOCTOR_ANIMS; each is drawn with its
    feet at the given point, because the frames are cropped to different widths."""

    def __init__(self, assets):
        self.anims = {}
        for name, (files, fps) in config.DOCTOR_ANIMS.items():
            frames = []
            for f in files:
                rel = f"{config.DOCTOR_DIR}/{f}.png"
                surf = assets.load_raw(rel)
                if surf is None:
                    surf = assets.placeholder(rel, (40, 80))
                surf = key_out(surf)
                w, h = surf.get_size()
                frames.append(pygame.transform.scale(surf, (w * config.DOCTOR_SCALE, h * config.DOCTOR_SCALE)))
            self.anims[name] = Animation(frames, len(frames) / fps, loop=True)
        self.name = "idle"
        self.t = 0.0

    def play(self, name):
        if name != self.name:
            self.name = name
            self.t = 0.0

    def update(self, dt):
        self.t += dt

    def image(self):
        return self.anims[self.name].frame_at(self.t)

    def draw(self, surf, feet, flip=False):
        img = self.image()
        if flip:
            img = pygame.transform.flip(img, True, False)
        rect = img.get_rect(midbottom=feet)
        surf.blit(img, rect)
        return rect
