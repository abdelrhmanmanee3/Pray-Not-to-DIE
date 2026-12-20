"""The hospital map on screen: background image, map->screen conversion and
the F3 debug overlay (rooms, beds, waypoints, walkable links).

All numbers come from config.LAYOUT["map"], in map-image pixels."""
import pygame

import config
from core.hospital import HospitalMap
from game import ui

ROOM_COLORS = {"office": (90, 160, 255), "ward_middle": (255, 120, 120), "ward_top_right": (255, 170, 60),
               "corridor": (200, 200, 200), "reception": (120, 230, 120), "ward_bottom_right": (230, 110, 230)}


class MapView:
    def __init__(self, assets):
        self.assets = assets
        self.layout = config.LAYOUT["map"]
        self.graph = HospitalMap(self.layout)
        self.background = assets.image(config.MAP_IMAGE, config.INTERNAL_SIZE)
        mw, mh = self.layout["image_size"]
        self.sx = config.INTERNAL_SIZE[0] / mw
        self.sy = config.INTERNAL_SIZE[1] / mh

    # ------------------------------------------------------------ conversion
    def to_screen(self, p):
        return (round(p[0] * self.sx), round(p[1] * self.sy))

    def rect_to_screen(self, r):
        x, y, w, h = r
        return pygame.Rect(round(x * self.sx), round(y * self.sy), round(w * self.sx), round(h * self.sy))

    def bed_rect(self, bed):
        return self.rect_to_screen(self.layout["beds"][bed]["rect"])

    def node_screen(self, name):
        return self.to_screen(self.graph.points[name])

    # ------------------------------------------------------------ drawing
    def draw_background(self, surf):
        surf.blit(self.background, (0, 0))

    def draw_overlay(self, surf):
        """F3: everything in the layout table, so numbers can be checked and nudged."""
        a = self.assets
        shade = pygame.Surface(config.INTERNAL_SIZE, pygame.SRCALPHA)
        shade.fill((0, 0, 0, 70))
        surf.blit(shade, (0, 0))
        for name, r in self.layout["rooms"].items():
            rect = self.rect_to_screen(r)
            color = ROOM_COLORS.get(name, (255, 255, 255))
            pygame.draw.rect(surf, color, rect, 3)
            ui.glow_text(surf, a, f"{name} {r}", 20, (rect.x + 6, rect.y + 4), color, glow=(0, 0, 0))
        for a_name, b_name in self.layout["links"]:
            pygame.draw.line(surf, (255, 255, 0), self.node_screen(a_name), self.node_screen(b_name), 3)
        for bed, info in self.layout["beds"].items():
            rect = self.bed_rect(bed)
            pygame.draw.rect(surf, (0, 255, 255), rect, 3)
            ui.glow_text(surf, a, str(bed), 40, rect.center, (0, 255, 255), glow=(0, 0, 0), anchor="center")
            arrow = "<" if info["face"] == "left" else ">"
            sx, sy = self.node_screen(info["node"])
            ui.glow_text(surf, a, arrow, 26, (sx, sy - 18), (0, 255, 255), glow=(0, 0, 0), anchor="center")
        special = {self.layout["spawn"]: (80, 255, 80), self.layout["exit"]: (255, 80, 80),
                   self.layout["desk"]: (80, 160, 255)}
        for name, p in self.graph.points.items():
            pos = self.to_screen(p)
            color = special.get(name, (255, 255, 255))
            pygame.draw.circle(surf, (0, 0, 0), pos, 9)
            pygame.draw.circle(surf, color, pos, 7)
            label = f"{name} {p[0]},{p[1]}"
            if name in special:
                label = label.upper()
            ui.glow_text(surf, a, label, 17, (pos[0] + 10, pos[1] + 4), color, glow=(0, 0, 0))
        ui.glow_text(surf, a, "F3 MAP DEBUG - map pixels, edit config.LAYOUT['map']   "
                              "cyan = beds (< > doctor faces)   green = spawn   red = exit   blue = desk",
                     24, (20, 1046), config.C_CREAM, glow=(0, 0, 0))
