"""Edge cases, headless, through the real screens: a player who treats nobody,
clicks during the walk-in, pauses at odd moments, mashes keys, lag spikes,
odd window sizes, missing art and broken save files."""
import json
import random

import pygame
import pytest

import config
from game import effects, walkers
from tests.test_flow import app, app_pos, click, key, play_sim, step  # noqa: F401  (app is a fixture)


def start_wave(app, mode, seed=1, wave=1):
    app.start_run(seed=seed)
    app.run.mode = mode
    while app.run.wave < wave:                 # jump ahead: record nothing, just move the wave on
        app.run.next_wave()
    click(app, app.state.start_rect)
    assert app.state_name == "SIM"
    return app.state


def run_to_results(app, dt=0.1, every=10, each_frame=None):
    s, frames = app.state, 0
    while app.state_name == "SIM":
        if each_frame:
            each_frame(s, frames)
        step(app, dt, draw=frames % every == 0)
        frames += 1
        assert frames < 20000, "the wave never ended"
    assert app.state_name == "RESULTS"
    step(app, draw=True)                       # the results screen draws too
    return s


def test_doctor_who_treats_nobody_loses_everyone_without_crashing(app):
    s = start_wave(app, config.MODE_PLAY)
    while s.intro:
        step(app, 0.1)
    key(app, pygame.K_SPACE)                   # start the clock without picking anyone
    assert not s.clock.paused
    s.clock.set_speed(len(config.SPEEDS) - 1)
    hands = []
    run_to_results(app, each_frame=lambda s, f: hands.append(
        sum(isinstance(fx, effects.ReaperHand) for fx in s.fx)))
    rec = app.run.records[-1]
    assert rec.player.deaths == len(s.patients)
    assert max(hands) >= 2                     # several Reaper arms at once are fine
    assert 0 <= app.run.total_score <= 100


def test_clicks_during_the_walk_in_are_refused(app):
    s = start_wave(app, config.MODE_PLAY)
    assert s.intro
    first = min(s.patients, key=lambda p: p.arrival)
    click(app, s.bed_rect(first.id))
    key(app, pygame.K_1)
    assert s.player.decisions == [] and s.waiting_first_pick()
    assert "walking in" in s.toast
    while s.intro:
        step(app, 0.1, draw=True)
    click(app, s.bed_rect(first.id))           # after the walk-in the same click works
    assert len(s.player.decisions) == 1 and not s.clock.paused


def test_pause_menu_freezes_the_walk_in(app):
    s = start_wave(app, config.MODE_WATCH)
    step(app, 0.3)
    key(app, pygame.K_ESCAPE)
    assert s.menu_open()
    left = s.intro_left
    for _ in range(30):
        step(app, 0.1, draw=True)
    assert s.intro_left == left and s.clock.time == 0
    key(app, pygame.K_ESCAPE)
    step(app, 0.3)
    assert s.intro_left < left


@pytest.mark.parametrize("mode", [config.MODE_WATCH, config.MODE_PLAY])
def test_lag_spikes_do_not_break_a_wave(app, mode):
    s = start_wave(app, mode, seed=5, wave=config.TOTAL_WAVES)

    def bot(s, frame):
        waiting = [p for p in s.patients if s.state_of(p) == "waiting"]
        if s.mode == config.MODE_PLAY and waiting and not s.intro:
            click(app, s.bed_rect(min(waiting, key=lambda p: p.burst).id))
    run_to_results(app, dt=3.0, every=1, each_frame=bot)   # 3 s frames: the game froze for a while


def test_mashing_beds_keys_and_speeds_on_every_wave(app):
    rng = random.Random(7)
    app.start_run(seed=11)
    app.run.mode = config.MODE_PLAY
    keys = [pygame.K_1 + i for i in range(8)] + [pygame.K_PLUS, pygame.K_MINUS, pygame.K_h, pygame.K_F3]
    while app.state_name != "VICTORY":
        if app.state_name == "INSPECT":
            click(app, app.state.start_rect)
        elif app.state_name == "SIM":
            def masher(s, frame):
                if s.menu_open():
                    key(app, pygame.K_SPACE)  # keep it running
                elif rng.random() < 0.5:
                    click(app, s.bed_rect(rng.randint(1, 8)))
                else:
                    key(app, rng.choice(keys))
            run_to_results(app, every=3, each_frame=masher)
        else:
            step(app, draw=True)
            key(app, pygame.K_RETURN)
    assert len(app.run.records) == config.TOTAL_WAVES


@pytest.mark.parametrize("size", [(320, 180), (1000, 300), (300, 1000), (2560, 1440), (1, 1)])
def test_odd_window_sizes_letterbox_and_click_right(app, size):
    s = start_wave(app, config.MODE_WATCH)
    app.window = pygame.display.set_mode(size, pygame.RESIZABLE)   # e.g. 1x1 = minimised
    for _ in range(5):
        step(app, draw=True)
        app.present()
    r = app.view_rect()
    assert app.window.get_rect().contains(r)
    if r.w >= 100:                              # a click still lands where it was aimed
        target = s.speed_rects[1].center
        back = app.to_internal(app_pos(app, target))
        assert abs(back[0] - target[0]) <= 2 + 1920 / r.w and abs(back[1] - target[1]) <= 2 + 1080 / r.h


def test_missing_art_uses_placeholders(app, monkeypatch):
    monkeypatch.setattr(walkers, "walk_frames", lambda assets, character: None)   # no walking frames
    monkeypatch.setattr(config, "REAPER_HAND_IMAGES", ("fx/nope_open.png", "fx/nope_closed.png"))
    s = start_wave(app, config.MODE_WATCH)
    assert s.hand_images is None and s.intro_left == 0      # nobody walks: straight into the wave
    s.fx.append(effects.ReaperHand(s.bed_rect(1), s.hand_images))   # the code-drawn hand
    s.clock.set_speed(len(config.SPEEDS) - 1)
    run_to_results(app, every=2)


@pytest.mark.parametrize("junk", ["", "{not json", "[]", json.dumps({"wave": "x", "records": 5}), "\x00\xff"])
def test_broken_save_and_settings_files_are_ignored(tmp_path, monkeypatch, junk):
    save, settings = tmp_path / "save.json", tmp_path / "settings.json"
    save.write_bytes(junk.encode("latin-1"))
    settings.write_bytes(junk.encode("latin-1"))
    monkeypatch.setattr(config, "SAVE_FILE", str(save))
    monkeypatch.setattr(config, "SETTINGS_FILE", str(settings))
    from game.app import App
    a = App()
    try:
        a.change("MENU")
        step(a, draw=True)
        assert a.state.saved is None            # no CONTINUE from a broken save
        click(a, a.state.zones["start"])
        assert a.state_name == "INSPECT"
    finally:
        pygame.quit()


def test_read_only_save_folder_does_not_crash(app, monkeypatch, tmp_path):
    blocked = tmp_path / "save.json"
    blocked.mkdir()                             # a folder where the file should be: every write fails
    monkeypatch.setattr(config, "SAVE_FILE", str(blocked))
    s = start_wave(app, config.MODE_WATCH)
    s.clock.set_speed(len(config.SPEEDS) - 1)
    run_to_results(app)                         # the wave end saves: must not crash
    app.start_run(seed=2)                       # a new run deletes the save: must not crash
