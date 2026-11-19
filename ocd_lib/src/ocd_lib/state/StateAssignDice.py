from ocd_lib.actions.interfaces.IAssignDiceAction import IAssignDiceAction
from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState


class StateAssignDice(AbcState):
    """Represent the phase in which players assign rolled dice to their stats."""

    def _execute(self, board: Board):
        """Prepare the assignment phase without changing the board."""
        return
    
    def isValidAction(self, action: IAction) -> bool:
        """Return whether ``action`` assigns dice to a player's stats, or is a skill used before."""
        return isinstance(action, (IAssignDiceAction, ISkillAction))
    
    def next(self, board: Board) -> type[AbcState]:
        """Return the player-action phase that follows dice assignment."""
        from ocd_lib.state.StatePlayer import StatePlayer

        return StatePlayer
    
    def after_action_execution(self, board: Board, action: IAction):
        """Handle a completed dice-assignment action."""
        return