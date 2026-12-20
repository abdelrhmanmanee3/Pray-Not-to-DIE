# Pray NOT to DIE

An OS CPU-scheduling game: the doctor is the CPU, patients are processes.

## Run (from this folder)

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python main.py

Keys: F11 fullscreen, F2 animation debug screen. Inspect screen: 1-5 algorithm,
M mode. SIM: SPACE pause, + / - speed; in "You're the Doctor" left-click (or 1-8)
picks who is treated next, right-click (or Shift+1-8) interrupts now.

## Build the exe

    .venv\Scripts\python -m pip install -r requirements-build.txt
    .venv\Scripts\python -m PyInstaller PrayNotToDie.spec --noconfirm

Gives one `dist\PrayNotToDie.exe` (about 65 MB) with all the art, sound and the
font inside; it runs on any Windows PC without Python. It starts in a few
seconds (it unpacks itself first). The save and settings files are written
next to the exe. The icon comes from `tools/make_icon.py`.

## Tests

    .venv\Scripts\python -m pytest -q
    .venv\Scripts\python demo.py example     # Gantt + averages of the hand-checked Wave 3 example

## Layout

    config.py    every tunable value and the LAYOUT table (all screen positions)
    core/        pure logic, never imports pygame: patient, schedulers (5 algorithms +
                 PlayerChoice), engine (WaveSim, run_wave), metrics, comparator,
                 scoring, wave_gen, run (state across waves)
    game/        pygame: app (window, letterbox, loop, state machine), assets, sprites, ui, clock
    game/states/ menu, inspect, sim, results, summary, final (GAME_OVER), debug
    assets/      art; fonts/ (Jersey 10, OFL 1.1)
    tests/       pytest

## Engine decisions (change in core/engine.py if you disagree)
- Tick order: arrivals -> expiry (t >= arrival+deadline) -> selection -> 1 unit of treatment.
- Anyone still in the queue at wave end is DEAD (death_time = wave length), whether they
  never started or started but did not finish. start_time is kept, so metrics can tell
  the two apart (started -> has a response time and treatment received).
- Mode 2 only: interrupting the running patient costs CONTEXT_SWITCH_TICKS idle ticks.
