from ocd_lib.actions.interfaces.IRollDiceAction import IRollDiceAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice


class StateRollDice(AbcState):
    """Represent the phase in which each player rolls their dice."""

    def __init__(self, board: Board) -> None:
        """Create the state and track players who have rolled their dice."""
        super().__init__(board)
        self.players_rolled_dice: list[int] = []

    def _execute(self, board: Board):
        """Start a new turn: reset the points of every player and their dice before new rolls are made."""
        for player in board.players:
            player.endTurn()
            player.dices = (0,0,0)
    
    def copy_for_simulation(self) -> "StateRollDice":
        """Copy the state, with its own list of the players who rolled their dice."""
        clone = super().copy_for_simulation()
        clone.players_rolled_dice = list(self.players_rolled_dice)
        return clone

    def isValidAction(self, action: IAction) -> bool:
        """Return whether this player can still roll their dice."""
        if not isinstance(action, IRollDiceAction):
            return False
        
        return action.player not in self.players_rolled_dice
    
    def next(self, board: Board) -> type[AbcState]:
        """Return the dice-assignment phase that follows the rolls."""
        return StateAssignDice

    def after_action_execution(self, board: Board, action: IAction):
        """Record the player after a valid dice-roll action is completed."""
        if not isinstance(action, IRollDiceAction):
            return
        self.players_rolled_dice.append(action.player)
        
        super().after_action_execution(board, action)
        
    