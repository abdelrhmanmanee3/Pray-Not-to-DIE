# Sounds and music

Put the audio files here with exactly these names (set in `config.SOUNDS`).
Any file that is missing is simply silent; the console lists the missing ones
at start-up. Every file you add must be royalty-free or self-made, and its
source goes in `CREDITS.md` at the repo root.

| name in code | file | when it plays |
|---|---|---|
| menu_music | beepbox_song.wav | loop on menu, inspect, results and end screens |
| wave_music | beepbox_song.wav | loop during a wave (same file: keeps playing) |
| click | ui_click.ogg | clicking any button |
| hover | ui_hover.ogg | mouse moves onto a button |
| select | bed_select.ogg | Mode 2: a patient is chosen |
| footstep | footstep.ogg | doctor walking (quiet) |
| treatment | treatment_loop.wav | loops while the doctor treats |
| heal | heal_chime.ogg | a patient is healed |
| death | death_toll.ogg | a patient dies |
| wave_win | wave_win.ogg | results with at least 1 star |
| wave_fail | wave_fail.ogg | results with 0 stars |
| tick | countdown_tick.ogg | inspect timer, last 5 seconds |

Formats: `.wav` or `.ogg` work for everything. Volumes per sound: `config.SOUND_GAIN`.
