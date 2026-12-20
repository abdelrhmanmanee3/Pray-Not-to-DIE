"""Simulation clock for the SIM screen: real time x speed, with pause.

The app loop already updates in fixed steps (config.FIXED_DT); this clock
turns those steps into engine ticks. At 1x one engine tick lasts
config.SECONDS_PER_TICK real seconds.
"""
import config


class SimClock:
    def __init__(self):
        self.speed_index = 0
        self.paused = False
        self.time = 0.0                  # simulation time in ticks (float)

    @property
    def speed(self):
        return config.SPEEDS[self.speed_index]

    def set_speed(self, index):
        self.speed_index = max(0, min(len(config.SPEEDS) - 1, index))
        self.paused = False

    def faster(self):
        self.set_speed(self.speed_index + 1)

    def slower(self):
        self.set_speed(self.speed_index - 1)

    def toggle_pause(self):
        self.paused = not self.paused

    def advance(self, dt):
        """Move sim time forward by one fixed update; returns ticks advanced."""
        if self.paused:
            return 0.0
        step = dt * self.speed / config.SECONDS_PER_TICK
        self.time += step
        return step
