"""Make the game icon from the Reaper's head on the menu art.

Usage (from the project folder):
    python tools/make_icon.py

Writes assets/icon.png (window icon) and assets/icon.ico (the exe's icon).
The .ico holds PNG images (allowed since Windows Vista), so no extra library
is needed to write it.
"""
import io
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402

import config  # noqa: E402

CROP = (950, 60, 500, 500)      # square around the Reaper's head, in launch_screen.png px
SIZES = (256, 64, 48, 32, 16)


def png_bytes(surf):
    buf = io.BytesIO()
    pygame.image.save(surf, buf, "icon.png")
    return buf.getvalue()


def write_ico(path, images):
    """ICO file = 6-byte header, one 16-byte entry per image, then the PNG data."""
    datas = [png_bytes(img) for img in images]
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for img, data in zip(images, datas):
        w = img.get_width()
        out += struct.pack("<BBBBHHII", w % 256, w % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(path, "wb") as f:
        f.write(out + b"".join(datas))


def main():
    pygame.init()
    pygame.display.set_mode((1, 1))
    art = pygame.image.load(os.path.join(config.ASSET_DIR, config.MENU_BACKGROUND)).convert_alpha()
    head = art.subsurface(CROP)
    images = [pygame.transform.smoothscale(head, (s, s)) for s in SIZES]
    pygame.image.save(images[0], os.path.join(config.ASSET_DIR, "icon.png"))
    write_ico(os.path.join(config.ASSET_DIR, "icon.ico"), images)
    print("wrote assets/icon.png and assets/icon.ico")


if __name__ == "__main__":
    main()
