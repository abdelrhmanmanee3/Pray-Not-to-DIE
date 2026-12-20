"""Asset manager: loads images and fonts once, caches them, never crashes on
missing art (a visible placeholder box with the file name is shown instead)."""
import os

import pygame

import config


class Assets:
    def __init__(self):
        self._images = {}      # (path, size) -> Surface
        self._fonts = {}       # (size, bold) -> Font
        self._texts = {}       # (text, size, color, bold) -> Surface
        self.missing = set()   # paths that failed to load (reported once)

    @staticmethod
    def full_path(rel_path):
        return os.path.join(config.ASSET_DIR, rel_path)

    def exists(self, rel_path):
        return os.path.isfile(self.full_path(rel_path))

    def load_raw(self, rel_path):
        """Load an image unscaled, or None if missing/broken."""
        try:
            return pygame.image.load(self.full_path(rel_path)).convert_alpha()
        except (FileNotFoundError, pygame.error):
            if rel_path not in self.missing:
                self.missing.add(rel_path)
                print(f"[assets] missing: {rel_path}")
            return None

    def image(self, rel_path, size=None):
        """Image scaled to `size` (w, h) if given. Missing -> placeholder."""
        key = (rel_path, size)
        if key not in self._images:
            surf = self.load_raw(rel_path)
            if surf is None:
                surf = self.placeholder(rel_path, size or (160, 160))
            elif size is not None and surf.get_size() != size:
                surf = pygame.transform.smoothscale(surf, size)
            self._images[key] = surf
        return self._images[key]

    def placeholder(self, name, size):
        """Magenta/black checker box with the missing file's name on it."""
        surf = pygame.Surface(size, pygame.SRCALPHA)
        w, h = size
        tile = 16
        for y in range(0, h, tile):
            for x in range(0, w, tile):
                dark = (x // tile + y // tile) % 2
                surf.fill((40, 0, 40, 230) if dark else (200, 0, 200, 230), (x, y, tile, tile))
        pygame.draw.rect(surf, (255, 255, 255), surf.get_rect(), 2)
        label = os.path.basename(name)
        font = self.font(max(12, min(22, w // max(1, len(label)) * 2)))
        lines = ["MISSING", label]
        for i, line in enumerate(lines):
            t = font.render(line, True, (255, 255, 255))
            surf.blit(t, t.get_rect(center=(w // 2, h // 2 + (i - 0.5) * font.get_height())))
        return surf

    def font(self, size, bold=False):
        key = (size, bold)
        if key not in self._fonts:
            # the pixel font is already heavy, so "bold" is just a slightly bigger size
            px = round(size * config.FONT_SCALE * (1.06 if bold else 1.0))
            try:
                f = pygame.font.Font(self.full_path(config.FONT_FILE), px)
            except (FileNotFoundError, pygame.error):
                print(f"[assets] missing font {config.FONT_FILE}, using default")
                f = pygame.font.Font(None, px)
            self._fonts[key] = f
        return self._fonts[key]

    def text(self, text, size, color=config.C_CREAM, bold=False):
        """Rendered text, cached (live numbers change, so the cache is capped)."""
        key = (str(text), size, tuple(color), bold)
        surf = self._texts.get(key)
        if surf is None:
            if len(self._texts) > 3000:
                self._texts.clear()
            surf = self.font(size, bold).render(str(text), config.FONT_ANTIALIAS, color)
            self._texts[key] = surf
        return surf
