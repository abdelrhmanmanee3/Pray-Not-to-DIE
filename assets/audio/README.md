# Sounds and music

Put the audio files here with exactly these names (set in `config.SOUNDS`).
Any file that is missing is simply silent; the console lists the missing ones
at start-up. Every file you add must be royalty-free or self-made, and its
source goes in `CREDITS.md` at the repo root.

| name in code | file | when it plays |
|---|---|---|
| menu_music | menu_music.ogg | loop on menu, inspect, results and end screens |
| wave_music | wave_music.ogg | loop during a wave |
| click | ui_click.wav | clicking any button |
| hover | ui_hover.wav | mouse moves onto a button |
| select | bed_select.wav | Mode 2: a patient is chosen |
| footstep | footstep.wav | doctor walking (quiet) |
| treatment | treatment_loop.wav | loops while the doctor treats |
| heal | heal_chime.wav | a patient is healed |
| death | death_toll.wav | a patient dies (short bell) |
| wave_win | wave_win.wav | results with at least 1 star |
| wave_fail | wave_fail.wav | results with 0 stars |
| tick | countdown_tick.wav | inspect timer, last 5 seconds |

Formats: `.wav` or `.ogg` work for everything; keep music as `.ogg`.
