# Source art

The original AI-generated sheets the game's sprites were cut from. The game does
not load these; re-run the tools below only if you change a sheet.

- `walk_sheets/` - patient walking sheets (Higgsfield PNGs 3x4, Gemini JPEGs 3x2,
  magenta background). Cut into `assets/patients_walk/<Name>/` with:

      .venv\Scripts\python tools/split_walk_sheets.py source_art/walk_sheets --preview walk_preview.png

  Frame counts and skipped frames are set in `config.py` (`WALK_SHEET_*`).

- `reaper_arm.jpeg` - the Reaper's arm, open hand and closed fist side by side
  (Gemini). Cut into `assets/fx/reaper_hand_open.png` and `reaper_hand_closed.png` with:

      .venv\Scripts\python tools/cut_reaper_arm.py source_art/reaper_arm.jpeg
