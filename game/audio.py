"""Sound manager: loads every sound once, never crashes on a missing file or a
missing sound card (that sound is just silent), and plays by name.

    audio.play("heal")             one-shot effect (or switch music for a music name)
    audio.loop("treatment", on)    start / stop a looping effect
    audio.music("wave_music")      change the music loop (no-op if already playing)

Volume = master x (music or effects) x per-sound gain; 0 when muted or the FX flag is off.
"""
import collections
import os

import pygame

import config


class Audio:
    def __init__(self, settings):
        self.settings = settings
        self.ok = pygame.mixer.get_init() is not None
        if not self.ok:
            try:
                pygame.mixer.init()
                self.ok = True
            except pygame.error:
                print("[audio] no sound device: running silent")
        self.sounds = {}            # effect name -> Sound
        self.music_files = {}       # music name -> path
        self.missing = []           # files that are not there (placeholders = silence)
        for name, file in config.SOUNDS.items():
            path = os.path.join(config.ASSET_DIR, config.AUDIO_DIR, file)
            if not os.path.isfile(path):
                self.missing.append(file)
            elif name in config.MUSIC:
                self.music_files[name] = path
            elif self.ok:
                try:
                    self.sounds[name] = pygame.mixer.Sound(path)
                except pygame.error:
                    self.missing.append(file)
        if self.missing:
            print(f"[audio] missing (silent for now): {', '.join(self.missing)}")
        self.history = collections.deque(maxlen=60)   # names asked for, newest last (tests / debug)
        self.current_music = None
        self.loops = {}             # name -> Channel of a running loop

    # ------------------------------------------------------------ volumes
    def effects_volume(self, name=None):
        s = self.settings
        if s["muted"] or not config.FX["sound"]:
            return 0.0
        return s["master"] * s["effects"] * config.SOUND_GAIN.get(name, 1.0)

    def music_volume(self):
        s = self.settings
        if s["muted"] or not config.FX["music"]:
            return 0.0
        return s["master"] * s["music"] * config.SOUND_GAIN.get(self.current_music, 1.0)

    def apply_volumes(self):
        """Call after a settings change: running music and loops follow at once."""
        if self.ok:
            pygame.mixer.music.set_volume(self.music_volume())
            for name, channel in self.loops.items():
                channel.set_volume(self.effects_volume(name))

    # ------------------------------------------------------------ playing
    def play(self, name):
        if name in config.MUSIC:
            self.music(name)
            return
        self.history.append(name)
        sound = self.sounds.get(name)
        volume = self.effects_volume(name)
        if sound is not None and volume > 0:
            sound.set_volume(volume)
            sound.play()

    def loop(self, name, on):
        """Keep a looping effect running while `on` is True (call every frame)."""
        if on and name not in self.loops:
            self.history.append(name)
            sound = self.sounds.get(name)
            channel = sound.play(loops=-1) if sound is not None else None
            if channel is not None:
                channel.set_volume(self.effects_volume(name))
                self.loops[name] = channel
            else:
                self.loops[name] = _Silent()
        elif not on and name in self.loops:
            self.loops.pop(name).stop()

    def stop_loops(self):
        for name in list(self.loops):
            self.loop(name, False)

    def music(self, name):
        if name == self.current_music:
            return
        old_path = self.music_files.get(self.current_music)
        self.current_music = name
        self.history.append(name)
        if not self.ok:
            return
        path = self.music_files.get(name)
        if path is None:
            pygame.mixer.music.fadeout(config.MUSIC_FADE_MS)
            return
        if path == old_path and pygame.mixer.music.get_busy():
            pygame.mixer.music.set_volume(self.music_volume())   # same song: keep playing
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(self.music_volume())
            pygame.mixer.music.play(loops=-1, fade_ms=config.MUSIC_FADE_MS)
        except pygame.error:
            print(f"[audio] cannot play {path}")


class _Silent:
    """Stands in for the channel of a loop whose file is missing."""
    def stop(self):
        pass

    def set_volume(self, v):
        pass
