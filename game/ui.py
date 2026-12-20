"""Drawing helpers for the dark-oak / iron / parchment look. All drawn in code."""
import math

import pygame

import config

# Clickable rects drawn this frame. The app uses last frame's list to play the
# hover and click sounds for every button without each screen doing it.
hot = []


def clickable(rect):
    hot.append(pygame.Rect(rect))


def text(surf, assets, s, size, pos, color=config.C_CREAM, anchor="topleft", bold=False):
    img = assets.text(s, size, color, bold)
    rect = img.get_rect(**{anchor: pos})
    surf.blit(img, rect)
    return rect


def glow_text(surf, assets, s, size, pos, color=config.C_CREAM, glow=config.C_GLOW,
              anchor="topleft", bold=True):
    """Cream text with a soft warm halo (the 'glowing' signboard text)."""
    halo = assets.text(s, size, glow, bold).copy()
    halo.set_alpha(70)
    rect = halo.get_rect(**{anchor: pos})
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (1, -1), (-1, 1)):
        surf.blit(halo, rect.move(dx, dy))
    return text(surf, assets, s, size, pos, color, anchor, bold)


def rivet(surf, x, y, r=6):
    pygame.draw.circle(surf, (20, 20, 24), (x + 1, y + 2), r)
    pygame.draw.circle(surf, config.C_IRON_LIGHT, (x, y), r)
    pygame.draw.circle(surf, (190, 190, 200), (x - r // 3, y - r // 3), max(1, r // 3))


def wood(surf, rect, plank=34, border=6, rivets=True):
    """Dark aged-oak planks with an iron frame and rivets in the corners."""
    rect = pygame.Rect(rect)
    pygame.draw.rect(surf, config.C_WOOD, rect)
    y = rect.top
    i = 0
    while y < rect.bottom:
        h = min(plank, rect.bottom - y)
        shade = config.C_WOOD if i % 2 == 0 else config.C_WOOD_LIGHT
        pygame.draw.rect(surf, shade, (rect.left, y, rect.width, h))
        # a few grain streaks, placed deterministically so they don't flicker
        for k in range(3):
            gx = rect.left + (i * 97 + k * 211) % max(1, rect.width - 60)
            pygame.draw.line(surf, config.C_WOOD_DARK, (gx, y + h // 2 + k - 1),
                             (gx + 40 + k * 15, y + h // 2 + k - 1), 1)
        pygame.draw.line(surf, config.C_WOOD_DARK, (rect.left, y), (rect.right - 1, y), 2)
        y += plank
        i += 1
    if border > 0:                          # width 0 would mean "fill" in pygame
        pygame.draw.rect(surf, config.C_IRON, rect, border)
        pygame.draw.rect(surf, (20, 20, 24), rect, 1)
    if rivets:
        m = border + 6
        for x, yy in ((rect.left + m, rect.top + m), (rect.right - m, rect.top + m),
                      (rect.left + m, rect.bottom - m), (rect.right - m, rect.bottom - m)):
            rivet(surf, x, yy)


def parchment(surf, rect):
    rect = pygame.Rect(rect)
    pygame.draw.rect(surf, config.C_PARCHMENT, rect, border_radius=6)
    inner = rect.inflate(-10, -10)
    pygame.draw.rect(surf, (236, 220, 180), inner, border_radius=4)
    pygame.draw.rect(surf, config.C_PARCHMENT_EDGE, rect, 3, border_radius=6)


def gems(surf, x, y, filled, total=config.PRIORITY_PIPS_MAX, size=22, gap=6):
    """Priority gems: `filled` coloured gems out of `total` (more = more urgent)."""
    color = config.PIP_COLORS.get(filled, config.PIP_EMPTY)
    for i in range(total):
        r = pygame.Rect(x + i * (size + gap), y, size, size)
        c = color if i < filled else config.PIP_EMPTY
        pygame.draw.rect(surf, (30, 20, 16), r.move(1, 2), border_radius=4)
        pygame.draw.rect(surf, c, r, border_radius=4)
        if i < filled:
            pygame.draw.rect(surf, tuple(min(255, v + 70) for v in c),
                             (r.x + 4, r.y + 3, size // 3, size // 4), border_radius=2)
        pygame.draw.rect(surf, (40, 28, 20), r, 2, border_radius=4)


def glow_rect(surf, rect, color=config.C_GREEN, strength=1.0, width=14):
    """Soft glow around a rectangle (hover / selected)."""
    rect = pygame.Rect(rect)
    layer = pygame.Surface((rect.w + width * 2, rect.h + width * 2), pygame.SRCALPHA)
    for i in range(width, 0, -2):
        a = min(255, int(110 * strength * (1 - i / width) ** 1.5) + 8)
        pygame.draw.rect(layer, (*color, a), (width - i, width - i, rect.w + i * 2, rect.h + i * 2),
                         4, border_radius=10)
    surf.blit(layer, (rect.x - width, rect.y - width))


def signboard(surf, assets, rect, label, size=40, hover=False, selected=False,
              color=config.C_CREAM, chains=True):
    """A hanging wooden sign used as a button."""
    rect = pygame.Rect(rect)
    clickable(rect)
    if chains:
        for cx in (rect.left + 30, rect.right - 30):
            pygame.draw.line(surf, config.C_IRON_LIGHT, (cx, rect.top - 14), (cx, rect.top), 3)
    if selected or hover:
        glow_rect(surf, rect, config.C_GREEN if selected else config.C_GLOW, 1.0 if selected else 0.7)
    wood(surf, rect, plank=max(12, rect.h // 3), border=4, rivets=False)
    if selected:
        pygame.draw.rect(surf, config.C_GREEN, rect, 4, border_radius=4)
    glow_text(surf, assets, label, size, rect.center, color, anchor="center")


def pulse(t, period=1.6):
    return 0.5 + 0.5 * math.sin(t * 2 * math.pi / period)


def star(surf, center, r, filled):
    x, y = center
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((x + rr * math.cos(ang), y + rr * math.sin(ang)))
    pygame.draw.polygon(surf, (255, 205, 70) if filled else (70, 62, 56), pts)
    pygame.draw.polygon(surf, (60, 40, 20), pts, 3)


def button(surf, assets, rect, label, mouse, t=0.0, size=34, green=False):
    """A clickable sign; returns its rect. Green = the main action on a screen."""
    rect = pygame.Rect(rect)
    hover = rect.collidepoint(mouse)
    if green:
        clickable(rect)
        glow_rect(surf, rect, config.C_GREEN, 0.9 + (0.6 if hover else 0.3) * pulse(t))
        pygame.draw.rect(surf, config.C_GREEN_DARK, rect, border_radius=8)
        pygame.draw.rect(surf, config.C_GREEN, rect, 3, border_radius=8)
        glow_text(surf, assets, label, size, rect.center, anchor="center", glow=config.C_GREEN)
    else:
        signboard(surf, assets, rect, label, size, hover=hover, chains=False)
    return rect


def patient_color(pid):
    return config.PATIENT_COLORS[(pid - 1) % len(config.PATIENT_COLORS)]


def gantt(surf, assets, rect, timeline, length, title=None, now=None, label_every=5):
    """Gantt strip. One cell per tick; idle = dark, context switch (doctor walking) = grey.
    `length` = ticks shown (use the same for two charts you want to compare).
    `now` (float ticks) draws a time cursor and hides the future."""
    from core.engine import SWITCH          # pure constant, no pygame in core
    rect = pygame.Rect(rect)
    top = rect.top
    if title:
        text(surf, assets, title, 26, (rect.x, rect.y), config.C_CREAM)
        top += 34
    bar = pygame.Rect(rect.x, top, rect.w, rect.bottom - top - 28)
    pygame.draw.rect(surf, (24, 20, 28), bar)
    length = max(1, length)
    cell = bar.w / length
    shown = min(len(timeline), length)                # ticks past the axis are not drawn
    if now is not None:
        shown = min(shown, int(math.ceil(now)))
    for t in range(shown):
        pid = timeline[t]
        x0 = bar.x + int(t * cell)
        x1 = bar.x + int((t + 1) * cell)
        if now is not None and t + 1 > now:           # the tick in progress, partly drawn
            x1 = bar.x + int(now * cell)
        r = pygame.Rect(x0, bar.y, max(1, x1 - x0), bar.h)
        if pid is None:
            pygame.draw.rect(surf, config.C_IDLE, r)
        elif pid == SWITCH:
            pygame.draw.rect(surf, config.C_WALK, r)
            if (t == 0 or timeline[t - 1] != SWITCH) and r.w >= 4:
                text(surf, assets, "walk", 18, (x0 + 3, bar.centery), (40, 40, 40), anchor="midleft")
        else:
            pygame.draw.rect(surf, patient_color(pid), r)
            # print the id at the start of each block
            if (t == 0 or timeline[t - 1] != pid) and r.w >= 4:
                text(surf, assets, f"P{pid}", 22, (x0 + 4, bar.centery), (20, 14, 10), anchor="midleft")
        pygame.draw.line(surf, (24, 20, 28), (x0, bar.y), (x0, bar.bottom - 1), 1)
    pygame.draw.rect(surf, config.C_IRON_LIGHT, bar, 2)
    for t in range(0, length + 1, label_every):
        x = bar.x + int(t * cell)
        pygame.draw.line(surf, config.C_IRON_LIGHT, (x, bar.bottom), (x, bar.bottom + 6), 2)
        text(surf, assets, str(t), 20, (x, bar.bottom + 6), config.C_GREY, anchor="midtop")
    if now is not None:
        x = bar.x + int(min(now, length) * cell)
        pygame.draw.line(surf, config.C_CREAM, (x, bar.y - 6), (x, bar.bottom + 4), 3)


def table(surf, assets, rect, headers, rows, widths, highlight=None, size=30, row_h=52, cells=None):
    """Simple table on parchment. widths = fraction of the width per column.
    highlight = {row index: colour} for rows to mark.
    cells = {(row, column): colour} for single cells to mark (e.g. the best value)."""
    rect = pygame.Rect(rect)
    parchment(surf, rect)
    x0 = rect.x + 24
    usable = rect.w - 48
    xs = [x0]
    for w in widths[:-1]:
        xs.append(xs[-1] + int(w * usable))
    y = rect.y + 18
    for x, h in zip(xs, headers):
        text(surf, assets, h, size - 4, (x, y), config.C_PARCHMENT_EDGE)
    y += row_h - 6
    pygame.draw.line(surf, config.C_PARCHMENT_EDGE, (x0, y - 6), (rect.right - 24, y - 6), 2)
    for i, row in enumerate(rows):
        if highlight and i in highlight:
            hl = pygame.Rect(rect.x + 10, y - 4, rect.w - 20, row_h - 4)
            pygame.draw.rect(surf, highlight[i], hl, border_radius=6)
        for c, (x, cell) in enumerate(zip(xs, row)):
            if cells and (i, c) in cells:
                img_w = assets.font(size).size(cell)[0]
                pygame.draw.rect(surf, cells[(i, c)], (x - 6, y - 3, img_w + 12, row_h - 10), border_radius=5)
            text(surf, assets, cell, size, (x, y), config.C_INK)
        y += row_h
    return y
