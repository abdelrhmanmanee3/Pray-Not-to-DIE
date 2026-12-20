"""State registry: name -> screen class. The state machine is App.change()."""
from game.states.debug import DebugState
from game.states.final import FinalState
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
    "GAME_OVER": FinalState,       # end of the run after TOTAL_WAVES (deaths never end it)
    "DEBUG": DebugState,
}
