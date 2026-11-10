from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState


class StateGameOver(AbcState):
    """Represent the terminal state reached when all players are defeated."""

    def _execute(self, board: Board):
        """Enter the game-over phase without applying further changes."""
        return
    
    def isValidAction(self, action: IAction) -> bool:
        """Return ``False`` because no action is allowed after game over."""
        return False
    
    def next(self, board: Board) -> type[AbcState]:
        """Raise an error because the game-over state has no successor."""
        raise ValueError("The game is now over")
    
    def after_action_execution(self, board: Board, action: IAction):
        """Ignore action notifications because no action can be executed."""
        return