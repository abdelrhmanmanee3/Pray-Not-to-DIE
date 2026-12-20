"""Cut AI walk sheets into one PNG per frame for each patient.

Usage (from the project folder):
    python tools/split_walk_sheets.py <folder with the sheets> [--preview out.png]

Each sheet is named after its character (Baker.png, Grandma2.jpeg, ...; case and
underscores are ignored when matching names in config.CHARACTERS). Rows are
config.WALK_SHEET_ROWS; columns are config.WALK_SHEET_COLS (or the override).

For every kept frame the tool:
  1. removes the magenta background (config.WALK_KEY_*),
  2. keeps the character and drops leftovers such as grid lines and JPEG specks,
  3. crops tight and scales to config.PATIENT_WALK_HEIGHT,
and writes assets/patients_walk/<name>/walk_<dir>_<n>.png (n counts from 1).
Frames listed as bad in config.WALK_SHEET_GOOD_FRAMES are skipped.

This is a build-time tool: the game only reads the PNGs it writes.
"""
import argparse
import glob
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # no window needed
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

import config  # noqa: E402

SHEET_TYPES = (".png", ".jpg", ".jpeg")
SPECK_PX = 8            # connected bits smaller than this are JPEG noise
KEEP_ZONE = 0.3         # keep extra bits (a cane, a teddy) within 30% of the body's box


def norm(name):
    return name.lower().replace("_", "").replace("-", "").replace(" ", "")


def is_background(r, g, b):
    """Magenta-ish: red and blue high, green far below both."""
    return (r >= config.WALK_KEY_MIN_RED and b >= config.WALK_KEY_MIN_BLUE
            and g < config.WALK_KEY_GREEN_RATIO * min(r, b))


def mask_box(mask):
    """Bounding box of every set pixel in a mask."""
    rects = mask.get_bounding_rects()
    return rects[0].unionall(rects[1:])


def body_mask(cell):
    """Mask of the character in one cell (background, grid lines, specks removed)."""
    w, h = cell.get_size()
    data = pygame.image.tobytes(cell, "RGB")
    mask = pygame.mask.Mask((w, h))
    for y in range(h):
        row = y * w * 3
        for x in range(w):
            i = row + x * 3
            if not is_background(data[i], data[i + 1], data[i + 2]):
                mask.set_at((x, y))
    parts = mask.connected_components(SPECK_PX)
    if not parts:
        return None
    body = max(parts, key=lambda m: m.count())
    zone = mask_box(body)
    zone = zone.inflate(int(zone.w * KEEP_ZONE), int(zone.h * KEEP_ZONE))
    keep = pygame.mask.Mask((w, h))
    for part in parts:
        if zone.contains(mask_box(part)):   # grid lines span the cell, so they fail
            keep.draw(part, (0, 0))
    return keep


def cut_frame(cell, height):
    """Transparent, tightly cropped frame scaled to `height` px (None if empty)."""
    mask = body_mask(cell)
    if mask is None:
        return None
    full = pygame.Surface(cell.get_size(), pygame.SRCALPHA)
    mask.to_surface(full, setsurface=cell.convert_alpha(), unsetcolor=(0, 0, 0, 0))
    box = mask_box(mask)
    frame = full.subsurface(box).copy()
    k = height / box.h
    return pygame.transform.smoothscale(frame, (max(1, round(box.w * k)), height))


def split_sheet(path, name):
    """Return {direction: [frames]} for one sheet."""
    sheet = pygame.image.load(path).convert()
    cols = config.WALK_SHEET_COLS_OVERRIDE.get(name, config.WALK_SHEET_COLS)
    rows = config.WALK_SHEET_ROWS
    cw, ch = sheet.get_width() // cols, sheet.get_height() // len(rows)
    good = config.WALK_SHEET_GOOD_FRAMES.get(name, {})
    height = config.PATIENT_WALK_HEIGHT_OVERRIDE.get(name, config.PATIENT_WALK_HEIGHT)
    result = {}
    for r, direction in enumerate(rows):
        frames = []
        for c in good.get(direction, range(1, cols + 1)):
            cell = sheet.subsurface(((c - 1) * cw, r * ch, cw, ch))
            frame = cut_frame(cell, height)
            if frame is None:
                print(f"  ! {name} {direction} column {c}: empty, skipped")
                continue
            if frame.get_width() > height:      # wider than tall: grid line or a merged neighbour
                print(f"  ! {name} {direction} column {c}: {frame.get_size()} looks wrong, check it")
            frames.append(frame)
        result[direction] = frames
    return result


def write_frames(name, frames):
    folder = os.path.join(config.ASSET_DIR, config.PATIENT_WALK_DIR, name)
    os.makedirs(folder, exist_ok=True)
    for old in glob.glob(os.path.join(folder, "walk_*.png")):
        os.remove(old)                          # a re-cut may keep fewer frames
    for direction, row in frames.items():
        for n, frame in enumerate(row, 1):
            pygame.image.save(frame, os.path.join(folder, f"{direction}_{n}.png"))


def save_preview(all_frames, path):
    """One row per character, every frame side by side, on a dark floor colour."""
    font = pygame.font.Font(None, 22)
    gap, label_w = 6, 110
    row_h = config.PATIENT_WALK_HEIGHT + 2 * gap
    width = label_w + max(sum(f.get_width() + gap for row in d.values() for f in row) + 2 * gap * 3
                          for d in all_frames.values())
    out = pygame.Surface((width, row_h * len(all_frames)))
    out.fill((58, 52, 48))
    for i, (name, frames) in enumerate(all_frames.items()):
        y = i * row_h
        out.blit(font.render(name, True, (240, 230, 210)), (gap, y + row_h // 2 - 8))
        x = label_w
        for row in frames.values():
            for f in row:
                out.blit(f, (x, y + row_h - gap - f.get_height()))
                x += f.get_width() + gap
            x += 2 * gap                        # a little space between directions
    pygame.image.save(out, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sheets", help="folder with the walk sheets")
    parser.add_argument("--preview", help="also save a contact sheet of every frame here")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))
    names = {norm(n): n for n in config.CHARACTERS}
    all_frames = {}
    for path in sorted(glob.glob(os.path.join(args.sheets, "*"))):
        stem, ext = os.path.splitext(os.path.basename(path))
        if ext.lower() not in SHEET_TYPES:
            continue
        name = names.get(norm(stem))
        if name is None:
            print(f"? {os.path.basename(path)}: no character called that in config.CHARACTERS, skipped")
            continue
        frames = split_sheet(path, name)
        write_frames(name, frames)
        all_frames[name] = frames
        counts = ", ".join(f"{d.split('_')[1]} {len(f)}" for d, f in frames.items())
        print(f"{name:10s} {counts}")
    missing = [n for n in config.CHARACTERS if n not in all_frames]
    print(f"\n{len(all_frames)} characters cut into {config.PATIENT_WALK_DIR}/."
          + (f" No sheet for: {', '.join(missing)}" if missing else ""))
    if args.preview and all_frames:
        save_preview(all_frames, args.preview)
        print(f"Preview: {args.preview}")


if __name__ == "__main__":
    main()
