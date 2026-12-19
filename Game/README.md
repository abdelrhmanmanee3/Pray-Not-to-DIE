# Pray NOT to DIE

Run the tests from this folder (D:\Game):

    python -m unittest discover -v

Layout: config.py (tunable values) | core/ (patient, schedulers, engine, wave_gen) | tests/

Decisions made (change in core/engine.py if you disagree):
- Tick order: arrivals -> expiry (t >= arrival+deadline) -> selection -> 1 unit of treatment.
- Anyone still in the queue at wave end is DEAD (death_time = wave length), whether they
  never started or started but did not finish. start_time is kept, so metrics can tell
  the two apart (started -> has a response time and treatment received).
