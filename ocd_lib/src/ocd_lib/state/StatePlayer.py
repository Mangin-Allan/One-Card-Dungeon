from typing import TYPE_CHECKING

from ocd_lib.actions.Interfaces.IPlayerAction import IPlayerAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateWin import StateWin

if TYPE_CHECKING:
    from ocd_lib.state.StateEndLvl import StateEndLvl
    from ocd_lib.state.StateMonster import StateMonster


class StatePlayer(AbcState):
    """Represent the phase in which players perform their actions."""

    def _execute(self, board: Board):
        """Prepare the player-action phase without changing the board."""
        return

    def isValidAction(self, action: IAction) -> bool:
        """Return whether ``action`` is a player action."""
        return isinstance(action, IPlayerAction)
    
    def next(self, board: Board) -> type[AbcState]:
        """Select the next state based on player health and map progress."""
        if board.current_map == None:
            raise ValueError("The board's current map is empty durring the StatePlayer phase")

        if all(
            player.hp <= 0
            for player in board.players
        ):
            return StateGameOver
        
        if len(board.current_map.monsters) == 0:
            if board.current_map_index == len(board.grids) - 1:
                return StateWin
            return StateEndLvl
        
        return StateMonster
    
    def after_action_execution(self, board: Board, action: IAction):
        """Handle a completed player action."""
        return


    