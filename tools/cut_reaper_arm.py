"""Cut the Reaper arm sheet (2 frames side by side: open hand, closed fist) into
config.REAPER_HAND_IMAGES.

Usage (from the project folder):
    python tools/cut_reaper_arm.py source_art/reaper_arm.jpeg

Both frames are cropped with the same box so they line up when swapped, scaled
to config.REAPER_HAND_HEIGHT, and the sleeve fades out towards the top-right
corner (where the arm is cut off), so it seems to come out of the dark.
Background removal is the same as for the walk sheets (config.WALK_KEY_*).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from split_walk_sheets import body_mask, mask_box  # noqa: E402  (also sets up the paths and SDL)

import pygame  # noqa: E402

import config  # noqa: E402

FADE_FROM = 0.55     # along the diagonal from the fingertips (0) to the top-right corner (1)


def fade_sleeve(img):
    """Fade alpha to 0 towards the top-right corner."""
    w, h = img.get_size()
    for y in range(h):
        for x in range(w):
            r, g, b, a = img.get_at((x, y))
            if a == 0:
                continue
            d = (x / w + (1 - y / h)) / 2                    # 0 = bottom-left ... 1 = top-right
            k = max(0.0, min(1.0, (d - FADE_FROM) / (1 - FADE_FROM)))
            img.set_at((x, y), (r, g, b, round(a * (1 - k * k))))
    return img


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    pygame.init()
    pygame.display.set_mode((1, 1))
    sheet = pygame.image.load(sys.argv[1]).convert()
    fw, fh = sheet.get_width() // 2, sheet.get_height()
    cuts, boxes = [], []
    for i in range(2):
        cell = sheet.subsurface((i * fw, 0, fw, fh))
        mask = body_mask(cell)
        full = pygame.Surface((fw, fh), pygame.SRCALPHA)
        mask.to_surface(full, setsurface=cell.convert_alpha(), unsetcolor=(0, 0, 0, 0))
        cuts.append(full)
        boxes.append(mask_box(mask))
    box = boxes[0].union(boxes[1])                           # one box: the frames stay aligned
    k = config.REAPER_HAND_HEIGHT / box.h
    size = (round(box.w * k), config.REAPER_HAND_HEIGHT)
    os.makedirs(os.path.join(config.ASSET_DIR, os.path.dirname(config.REAPER_HAND_IMAGES[0])), exist_ok=True)
    for full, rel in zip(cuts, config.REAPER_HAND_IMAGES):
        img = fade_sleeve(pygame.transform.smoothscale(full.subsurface(box), size))
        pygame.image.save(img, os.path.join(config.ASSET_DIR, rel))
        print(f"{rel}: {size[0]}x{size[1]}")


if __name__ == "__main__":
    main()
