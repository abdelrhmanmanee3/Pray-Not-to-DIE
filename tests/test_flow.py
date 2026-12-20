"""Whole-game flow with a simple bot, headless (no window): MENU -> INSPECT ->
SIM -> RESULTS -> WAVE_SUMMARY -> ... -> VICTORY, in both modes, plus leaving
a run (GAME_OVER). Uses the real screens and the real input handling."""
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

import config


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SAVE_FILE", str(tmp_path / "save.json"))   # never touch the real save
    monkeypatch.setattr(config, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    from game.app import App
    a = App()
    yield a
    pygame.quit()


def click(app, rect):
    app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=app_pos(app, rect.center)))


def app_pos(app, internal):
    """Internal (1920x1080) point -> window point, the inverse of App.to_internal."""
    r = app.view_rect()
    return (r.x + internal[0] * r.w / config.INTERNAL_SIZE[0], r.y + internal[1] * r.h / config.INTERNAL_SIZE[1])


def key(app, k):
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""))


def step(app, dt=0.1, draw=False):
    app.state.update(dt)
    app.tick_fade(dt)
    if draw:
        app.draw()


def play_sim(app, rng):
    """Mode 1 just runs; the Mode 2 bot clicks the shortest waiting patient when the doctor is free."""
    s = app.state
    s.clock.set_speed(len(config.SPEEDS) - 1)
    frames = 0
    while app.state_name == "SIM":
        if s.mode == config.MODE_PLAY:
            waiting = [p for p in s.patients if s.state_of(p) == "waiting"]
            free = s.sim.current is None and s.sim.switch_left == 0
            if waiting and (free or rng.random() < 0.02):
                click(app, s.bed_rect(min(waiting, key=lambda p: p.burst).id))
        step(app, draw=frames % 50 == 0)
        frames += 1
        assert frames < 5000, "the wave never ended"


def play_run(app, mode, seed):
    rng = random.Random(seed)
    app.change("MENU")
    step(app, draw=True)
    click(app, app.state.zones["start"])
    assert app.state_name == "INSPECT"
    app.run.seed = seed
    app.run.mode = mode
    app.run.algorithm_index = rng.randrange(len(config.ALGORITHMS))
    visited = []
    while app.state_name not in ("VICTORY", "GAME_OVER"):
        visited.append(app.state_name)
        if app.state_name == "INSPECT":
            step(app, draw=True)
            click(app, app.state.start_rect)
        elif app.state_name == "SIM":
            play_sim(app, rng)
        elif app.state_name in ("RESULTS", "WAVE_SUMMARY"):
            step(app, draw=True)
            key(app, pygame.K_RETURN)
        assert len(visited) < 100
    step(app, draw=True)
    return visited


@pytest.mark.parametrize("mode", [config.MODE_WATCH, config.MODE_PLAY])
def test_bot_plays_every_wave_to_victory(app, mode):
    for seed in (1, 2):
        visited = play_run(app, mode, seed)
        assert app.state_name == "VICTORY"
        assert visited.count("SIM") == config.TOTAL_WAVES
        assert visited[:4] == ["INSPECT", "SIM", "RESULTS", "WAVE_SUMMARY"]
        assert len(app.run.records) == config.TOTAL_WAVES
        assert not os.path.exists(config.SAVE_FILE)      # a finished run leaves no save behind


def test_quit_to_menu_keeps_the_run_and_results_menu_is_game_over(app):
    rng = random.Random(2)
    app.start_run(seed=3)
    click(app, app.state.start_rect)
    play_sim(app, rng)                                   # wave 1 done and saved
    key(app, pygame.K_RETURN)                            # results -> summary
    click(app, app.state.next_rect)
    assert app.state_name == "INSPECT" and app.run.wave == 2
    click(app, app.state.start_rect)
    s = app.state
    s.clock.paused = True
    step(app, draw=True)                                 # pause menu: RESUME, SETTINGS, QUIT TO MENU
    click(app, s.settings_rect)
    assert app.state_name == "SETTINGS"
    key(app, pygame.K_ESCAPE)
    assert app.state is s and s.clock.paused             # back in the paused wave
    click(app, s.leave_rect)
    assert app.state_name == "MENU" and os.path.exists(config.SAVE_FILE)
    step(app, draw=True)
    click(app, app.state.zones["continue"])
    assert (app.state_name, app.run.wave, len(app.run.records)) == ("INSPECT", 2, 1)   # this wave restarts
    click(app, app.state.start_rect)
    play_sim(app, rng)
    click(app, app.state.buttons["menu"])                # leaving from the results ends the run
    assert app.state_name == "GAME_OVER"
    step(app, draw=True)
    click(app, app.state.retry_rect)
    assert (app.state_name, app.run.seed, app.run.wave, len(app.run.records)) == ("INSPECT", 3, 1, 0)


def test_saved_run_shows_continue_on_the_menu(app):
    rng = random.Random(0)
    app.start_run(seed=4)
    click(app, app.state.start_rect)
    play_sim(app, rng)                                   # wave 1 done -> saved
    assert app.state_name == "RESULTS" and os.path.exists(config.SAVE_FILE)
    app.change("MENU")
    step(app, draw=True)
    assert app.state.saved is not None and app.state.saved.wave == 2
    click(app, app.state.zones["continue"])
    assert (app.state_name, app.run.wave, len(app.run.records)) == ("INSPECT", 2, 1)


def test_help_and_replay_return_to_the_same_screen_and_score_nothing(app):
    rng = random.Random(1)
    app.start_run(seed=6)
    inspect = app.state
    key(app, pygame.K_h)                                 # HOW IT WORKS from inspect ...
    assert app.state_name == "HELP" and app.state.highlight == config.WAVES[0]["teaches"]
    step(app, draw=True)
    key(app, pygame.K_ESCAPE)
    assert app.state is inspect                          # ... and back, nothing restarted
    click(app, inspect.start_rect)
    play_sim(app, rng)
    results = app.state
    saved = open(config.SAVE_FILE).read()
    click(app, results.buttons["help"])                  # HOW IT WORKS from results
    step(app, draw=True)
    key(app, pygame.K_ESCAPE)
    assert app.state is results
    click(app, results.buttons["replay_next"])
    chosen = results.replay_index
    click(app, results.buttons["replay"])                # replay the same wave with another algorithm
    s = app.state
    assert (app.state_name, s.mode, s.algorithm) == ("SIM", config.MODE_WATCH, config.ALGORITHMS[chosen][0])
    assert [p.arrival for p in s.patients] == [p.arrival for p in app.run.patients()]
    play_sim(app, rng)
    assert app.state is results                          # back to the same results
    assert len(app.run.records) == 1 and open(config.SAVE_FILE).read() == saved   # nothing recorded


def test_the_game_asks_for_the_right_sounds(app):
    key(app, pygame.K_m)                                 # global mute ...
    assert app.settings["muted"] and open(config.SETTINGS_FILE).read().count('"muted": true')
    key(app, pygame.K_m)                                 # ... and back
    app.start_run(seed=8)
    for _ in range(int(config.INSPECT_SECONDS / 0.1) + 2):   # let the countdown run out
        step(app)
    assert list(app.audio.history).count("tick") == config.COUNTDOWN_TICKS
    assert app.state_name == "SIM" and app.audio.current_music == "wave_music"
    play_sim(app, random.Random(0))
    heard = list(app.audio.history)
    for name in ("footstep", "treatment", "heal"):
        assert name in heard
    deaths = sum(p.died for p in app.run.records[-1].player.patients)
    assert heard.count("death") == deaths
    assert heard[-2] in ("wave_win", "wave_fail") and heard[-1] == "menu_music"
    assert not app.audio.loops                           # the treatment loop stopped with the wave


def test_heal_and_death_effects_follow_the_events_and_can_be_switched_off(app, monkeypatch):
    from game import effects
    assert effects.run_health([], 1, 0, 0) == 1.0
    app.start_run(seed=21)
    app.run.wave, app.run.algorithm_index = 4, 3        # rush hour under Priority: someone dies
    app.change("SIM")
    s = app.state
    kinds = set()
    s.clock.set_speed(len(config.SPEEDS) - 1)
    while app.state_name == "SIM":
        kinds |= {type(f).__name__ for f in s.fx}
        step(app, 1 / 30, draw=True)
    assert {"HealFX", "DeathFlicker", "ReaperHand", "FloatText", "Shake"} <= kinds
    for flag in ("heal_glow", "death_flicker", "reaper_hand", "floating_text", "screen_shake"):
        monkeypatch.setitem(config.FX, flag, False)
    app.run.retry_wave()
    app.change("SIM")
    s = app.state
    s.clock.set_speed(len(config.SPEEDS) - 1)
    while app.state_name == "SIM":
        assert not s.fx
        step(app, 1 / 30)


def test_settings_screen_fullscreen_hint_and_transition_flag(app, monkeypatch):
    app.change("SETTINGS", back=(app.state, "MENU"))
    s = app.state
    keys = [k for k, _, _ in s.rows]
    assert keys == ["master", "music", "effects", "muted", "fullscreen", "hint"]
    s.toggle(keys.index("hint"))
    s.toggle(keys.index("fullscreen"))
    assert app.settings["hint"] and app.settings["fullscreen"] == app.fullscreen
    s.toggle(keys.index("fullscreen"))
    assert not app.fullscreen and not app.settings["fullscreen"]
    key(app, pygame.K_ESCAPE)
    assert app.state_name == "MENU"
    app.start_run(seed=1)
    app.run.mode = config.MODE_PLAY
    click(app, app.state.start_rect)
    step(app)
    assert app.state.hint_id is not None                 # the hint setting reaches Mode 2
    monkeypatch.setitem(config.FX, "transitions", False)
    app.tick_fade(1.0)
    app.change("MENU")
    assert app.fade_left == 0                            # no cross-fade when switched off
