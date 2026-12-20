"""Sound manager and settings: missing files are silent, real files load,
volumes follow the settings, and the game asks for the right sounds."""
import os
import struct
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

import config
from game.audio import Audio
from game.settings import load_settings, save_settings


def write_wav(path, seconds=0.05):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(b"".join(struct.pack("<h", (i % 50) * 400) for i in range(int(22050 * seconds))))


@pytest.fixture
def no_assets(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ASSET_DIR", str(tmp_path))
    pygame.init()
    yield tmp_path
    pygame.quit()


def test_missing_files_are_silent_not_fatal(no_assets):
    audio = Audio(dict(config.SETTINGS_DEFAULT))
    assert sorted(audio.missing) == sorted(config.SOUNDS.values())
    audio.play("heal")
    audio.loop("treatment", True)
    audio.music("wave_music")
    audio.loop("treatment", False)
    assert list(audio.history) == ["heal", "treatment", "wave_music"]


def test_a_real_file_loads_and_volume_follows_settings(no_assets):
    (no_assets / config.AUDIO_DIR).mkdir()
    write_wav(no_assets / config.AUDIO_DIR / config.SOUNDS["footstep"])
    settings = {"master": 0.5, "music": 0.4, "effects": 0.8, "muted": False}
    audio = Audio(settings)
    if not audio.ok:
        pytest.skip("no audio device in this environment")
    assert "footstep" in audio.sounds and config.SOUNDS["footstep"] not in audio.missing
    audio.play("footstep")                                       # plays without error
    assert audio.effects_volume("footstep") == pytest.approx(0.5 * 0.8 * config.SOUND_GAIN["footstep"])
    assert audio.music_volume() == pytest.approx(0.5 * 0.4)
    settings["muted"] = True
    assert audio.effects_volume("footstep") == 0 and audio.music_volume() == 0


def test_settings_round_trip_and_broken_file(tmp_path):
    path = tmp_path / "settings.json"
    s = load_settings(path)                                      # no file -> defaults
    assert s == config.SETTINGS_DEFAULT
    s["music"], s["muted"] = 0.3, True
    save_settings(s, path)
    assert load_settings(path) == s
    path.write_text("{ not json")
    assert load_settings(path) == config.SETTINGS_DEFAULT
