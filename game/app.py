"""The window, letterbox scaling, the fixed-timestep loop and the state machine.

Every state draws on one 1920x1080 surface (`self.screen`); `present()` scales
it into the window with black bars, and mouse positions are mapped back.
"""
import pygame

import config
from game.assets import Assets

MOUSE_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION)


def set_cursor(hand):
    """Hand pointer over clickable things, arrow elsewhere (ignored where the
    system has no cursors, e.g. the headless test driver)."""
    try:
        pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW)
    except pygame.error:
        pass


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(config.TITLE)
        self.window = pygame.display.set_mode(config.WINDOW_SIZE, pygame.RESIZABLE)
        self.fullscreen = False
        self.screen = pygame.Surface(config.INTERNAL_SIZE)
        self.assets = Assets()
        self.run = None              # core.run.RunState while a run is going on
        self.running = True
        self.state = None
        self.state_name = None
        self.fade_from, self.fade_left = None, 0.0   # cross-fade between screens
        self.change("MENU")

    # ---------------------------------------------------------------- states
    def change(self, name, **kwargs):
        from game.states import STATES       # imported here: states import App helpers
        self.fade_from = self.screen.copy()  # last frame of the old screen, faded out on top
        self.fade_left = config.FADE_SECONDS
        self.state = STATES[name](self, **kwargs)
        self.state_name = name
        set_cursor(False)                    # every screen starts with the normal arrow

    def start_run(self, seed=None):
        from core.run import RunState, delete_save
        delete_save()                        # a new run replaces any saved one
        self.run = RunState.new(seed if seed is not None else config.RUN_SEED)
        self.change("INSPECT")

    def resume_run(self, run):
        self.run = run
        self.change("INSPECT")

    def draw(self):
        """Draw the screen, then the old screen fading out over it after a change."""
        self.state.draw(self.screen)
        if self.fade_left > 0 and self.fade_from is not None:
            self.fade_from.set_alpha(int(255 * self.fade_left / config.FADE_SECONDS))
            self.screen.blit(self.fade_from, (0, 0))

    def tick_fade(self, dt):
        self.fade_left = max(0.0, self.fade_left - dt)

    def quit(self):
        self.running = False

    # ---------------------------------------------------------------- scaling
    def view_rect(self):
        """Where the 1920x1080 picture sits inside the window (letterboxed)."""
        ww, wh = self.window.get_size()
        iw, ih = config.INTERNAL_SIZE
        scale = min(ww / iw, wh / ih)
        w, h = int(iw * scale), int(ih * scale)
        return pygame.Rect((ww - w) // 2, (wh - h) // 2, w, h)

    def to_internal(self, pos):
        r = self.view_rect()
        iw, ih = config.INTERNAL_SIZE
        return (int((pos[0] - r.x) * iw / max(1, r.w)), int((pos[1] - r.y) * ih / max(1, r.h)))

    def mouse_pos(self):
        return self.to_internal(pygame.mouse.get_pos())

    def present(self):
        r = self.view_rect()
        self.window.fill((0, 0, 0))
        if r.size == self.screen.get_size():
            self.window.blit(self.screen, r)
        else:
            scale = pygame.transform.smoothscale if config.SMOOTH_SCALING else pygame.transform.scale
            self.window.blit(scale(self.screen, r.size), r)
        pygame.display.flip()

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode(config.WINDOW_SIZE, pygame.RESIZABLE)

    # ---------------------------------------------------------------- loop
    def handle(self, event):
        if event.type == pygame.QUIT:
            self.quit()
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.toggle_fullscreen()
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
            if self.state_name == "DEBUG":
                self.state.close()
            else:
                self.change("DEBUG", back=(self.state, self.state_name))
            return
        if event.type in MOUSE_EVENTS:
            event = pygame.event.Event(event.type, {**event.dict, "pos": self.to_internal(event.pos)})
        self.state.handle(event)

    def frame(self, dt, events):
        """One frame: events, fixed updates already split by the caller, draw."""
        for e in events:
            self.handle(e)
        self.state.update(dt)
        self.tick_fade(dt)
        self.draw()

    def loop(self):
        clock = pygame.time.Clock()
        acc = 0.0
        while self.running:
            acc += min(clock.tick(config.FPS) / 1000, 0.25)   # cap after a stall
            for e in pygame.event.get():
                self.handle(e)
            # fixed timestep: the game logic always advances in equal steps
            while acc >= config.FIXED_DT and self.running:
                self.state.update(config.FIXED_DT)
                self.tick_fade(config.FIXED_DT)
                acc -= config.FIXED_DT
            self.draw()
            self.present()
        pygame.quit()
