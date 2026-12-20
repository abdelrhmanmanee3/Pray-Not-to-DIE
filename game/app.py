"""The window, letterbox scaling, the fixed-timestep loop and the state machine.

Every state draws on one 1920x1080 surface (`self.screen`); `present()` scales
it into the window with black bars, and mouse positions are mapped back.
"""
import os

import pygame

import config
from game import ui
from game.assets import Assets
from game.audio import Audio
from game.settings import load_settings, save_settings

MOUSE_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION)


def make_dpi_aware():
    """Windows only: ask for real screen pixels. Without this, on a screen set
    to 125% scaling Windows hands pygame a smaller fake screen and stretches
    the finished picture up, which blurs everything. Must run before pygame.init."""
    if not config.DPI_AWARE:
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)     # per-monitor aware
    except (AttributeError, OSError):
        pass                                               # not Windows, or too old: no-op


def system_scale():
    """Windows display scaling as a factor (125% -> 1.25); 1.0 elsewhere."""
    try:
        import ctypes
        return ctypes.windll.user32.GetDpiForSystem() / 96
    except (AttributeError, OSError):
        return 1.0


def window_size():
    """Starting window: WINDOW_SIZE times the Windows scaling, so it looks the
    same size on every screen, but never more than WINDOW_SCREEN_FILL of it."""
    w, h = config.WINDOW_SIZE
    k = system_scale() if config.DPI_AWARE else 1.0
    try:
        sw, sh = pygame.display.get_desktop_sizes()[0]
        k = min(k, sw * config.WINDOW_SCREEN_FILL / w, sh * config.WINDOW_SCREEN_FILL / h)
    except (pygame.error, IndexError):
        pass
    return int(w * k), int(h * k)


def set_cursor(hand):
    """Hand pointer over clickable things, arrow elsewhere (ignored where the
    system has no cursors, e.g. the headless test driver)."""
    try:
        pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW)
    except pygame.error:
        pass


class App:
    def __init__(self):
        make_dpi_aware()
        pygame.init()
        pygame.display.set_caption(config.TITLE)
        icon = os.path.join(config.ASSET_DIR, config.ICON_FILE)
        if os.path.exists(icon):                  # window and taskbar icon (made by tools/make_icon.py)
            pygame.display.set_icon(pygame.image.load(icon))
        self.window_size = window_size()
        self.window = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        self.fullscreen = False
        self.screen = pygame.Surface(config.INTERNAL_SIZE)
        self.assets = Assets()
        self.settings = load_settings()
        self.audio = Audio(self.settings)
        self.hover_rect = None       # button under the mouse (for the hover sound)
        # The game always starts in a window; F11 (or Settings) switches to
        # fullscreen while playing.
        self.settings["fullscreen"] = False
        self.run = None              # core.run.RunState while a run is going on
        self.running = True
        self.state = None
        self.state_name = None
        self.fade_from, self.fade_left = None, 0.0   # cross-fade between screens
        self.preload()
        self.change("MENU")

    def preload(self):
        """Load and scale the heavy art once at start-up (it used to cause a
        short freeze when the inspect and SIM screens first opened), with a
        progress bar while it runs."""
        from game import sprites
        from game.map_view import MapView
        sim_w = MapView(self.assets).bed_rect(1).width
        _, _, bw, bh = config.LAYOUT["inspect"]["card_bed"]
        jobs = [lambda: self.assets.image(config.MENU_BACKGROUND, config.INTERNAL_SIZE),
                lambda: self.assets.image(config.MAP_IMAGE, config.INTERNAL_SIZE)]
        for name in config.CHARACTERS:
            jobs.append(lambda n=name: (sprites.bed_frames(self.assets, n, sim_w),
                                        sprites.bed_icon(self.assets, n, (bw - 16, bh - 12))))
        for i, job in enumerate(jobs):
            if config.FX["loading_screen"]:
                self.draw_loading(i / len(jobs))
            job()

    def draw_loading(self, done):
        """Loading placeholder: title, LOADING and a progress bar (no art needed)."""
        pygame.event.pump()                  # keep the window responsive
        s = self.screen
        s.fill(config.C_BG)
        ui.glow_text(s, self.assets, config.TITLE.upper(), 90, (960, 380), anchor="center")
        ui.text(s, self.assets, "LOADING...", 36, (960, 500), config.C_CREAM, anchor="center")
        bar = pygame.Rect(560, 560, 800, 26)
        pygame.draw.rect(s, config.C_IRON, bar.inflate(10, 10), border_radius=8)
        pygame.draw.rect(s, (20, 22, 20), bar, border_radius=6)
        if done > 0:
            pygame.draw.rect(s, config.C_GREEN, (bar.x, bar.y, round(bar.w * done), bar.h), border_radius=6)
        self.present()

    # ---------------------------------------------------------------- states
    def change(self, name, **kwargs):
        from game.states import STATES       # imported here: states import App helpers
        self.start_fade()
        self.audio.stop_loops()              # e.g. the treatment loop of the SIM screen
        self.state = STATES[name](self, **kwargs)
        self.state_name = name
        if name in config.STATE_MUSIC:
            self.audio.music(config.STATE_MUSIC[name])
        set_cursor(False)                    # every screen starts with the normal arrow

    def start_fade(self):
        """Keep the last frame of the old screen; draw() fades it out over the new one."""
        if config.FX["transitions"]:
            self.fade_from = self.screen.copy()
            self.fade_left = config.FADE_SECONDS

    def go_back(self, back):
        """Return to a screen that is still alive (help, settings, replay, debug)."""
        self.start_fade()
        self.audio.stop_loops()
        self.state, self.state_name = back

    def set_setting(self, key, value):
        """Change one player setting, save it and apply it right away."""
        self.settings[key] = value
        save_settings(self.settings)
        self.audio.apply_volumes()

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
        ui.hot.clear()                       # the screen registers its buttons while drawing
        self.state.draw(self.screen)
        if self.settings["muted"]:
            ui.text(self.screen, self.assets, "MUTED  [M]", 20, (12, config.INTERNAL_SIZE[1] - 8),
                    config.C_GREY, anchor="bottomleft")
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
            iw, ih = config.INTERNAL_SIZE
            exact = r.w % iw == 0 and r.h % ih == 0          # exactly 2x, 3x...: hard pixels
            smooth = config.SMOOTH_SCALING and not exact
            scale = pygame.transform.smoothscale if smooth else pygame.transform.scale
            self.window.blit(scale(self.screen, r.size), r)
        pygame.display.flip()

    def toggle_fullscreen(self, save=True):
        self.fullscreen = not self.fullscreen
        try:
            if self.fullscreen:
                self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            else:
                self.window = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        except pygame.error:
            self.fullscreen = not self.fullscreen
            self.window = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        if save:
            self.set_setting("fullscreen", self.fullscreen)

    # ---------------------------------------------------------------- loop
    def handle(self, event):
        if event.type == pygame.QUIT:
            self.quit()
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.toggle_fullscreen()
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
            self.audio.stop_loops()
            if self.state_name == "DEBUG" and self.state.back:
                self.state.close()
            else:
                self.change("DEBUG", back=(self.state, self.state_name))
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
            self.set_setting("muted", not self.settings["muted"])
            return
        if event.type in MOUSE_EVENTS:
            event = pygame.event.Event(event.type, {**event.dict, "pos": self.to_internal(event.pos)})
            self.button_sounds(event)
        self.state.handle(event)

    def button_sounds(self, event):
        """Hover and click sounds for every button drawn last frame (see ui.hot)."""
        if not config.FX["ui_sounds"]:
            return
        under = next((r for r in ui.hot if r.collidepoint(event.pos)), None)
        if event.type == pygame.MOUSEMOTION:
            key = tuple(under) if under else None
            if key != self.hover_rect:
                self.hover_rect = key
                if under:
                    self.audio.play("hover")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and under:
            self.audio.play("click")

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
