"""Base class for screens. One state is active at a time (see game/app.py)."""


class State:
    def __init__(self, app, **kwargs):
        self.app = app
        self.assets = app.assets

    def handle(self, event):
        pass

    def update(self, dt):
        pass

    def draw(self, surf):
        pass
