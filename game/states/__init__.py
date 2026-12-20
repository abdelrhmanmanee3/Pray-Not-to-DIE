"""State registry: name -> screen class. The state machine is App.change()."""
from game.states.debug import DebugState
from game.states.final import FinalState
from game.states.game_over import GameOverState
from game.states.help import HelpState
from game.states.settings import SettingsState
from game.states.inspect import InspectState
from game.states.menu import MenuState
from game.states.results import ResultsState
from game.states.sim import SimState
from game.states.summary import SummaryState

STATES = {
    "MENU": MenuState,
    "INSPECT": InspectState,
    "SIM": SimState,
    "RESULTS": ResultsState,
    "WAVE_SUMMARY": SummaryState,
    "VICTORY": FinalState,         # every wave done (nobody loses: deaths never end a run)
    "GAME_OVER": GameOverState,    # the player left the run early
    "SETTINGS": SettingsState,     # volumes etc. (returns to the screen that opened it)
    "HELP": HelpState,             # HOW IT WORKS cheat sheet (returns to the screen that opened it)
    "DEBUG": DebugState,
}
