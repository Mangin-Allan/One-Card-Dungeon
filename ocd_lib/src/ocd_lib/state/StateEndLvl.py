from ocd_lib.actions.interfaces.IEndLvlAction import IEndLVLAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState


class StateEndLvl(AbcState):
    """Represent the phase that creates the next level and rewards players."""
    
    def __init__(self, board: Board) -> None:
        """Create the state and track players who have received their reward."""
        super().__init__(board)
        self.rewarded_player: list[int] = []

    def _execute(self, board: Board):
        """Reset the players for the next level and create the map following the current level."""
        if board.current_map_index == None:
            raise ValueError("The board's current map is empty durring the StateEndLvl phase")

        for player in board.players:
            player.endLvl()
        board.createMap(board.current_map_index + 1)

    def copy_for_simulation(self) -> "StateEndLvl":
        """Copy the state, with its own list of the rewarded players."""
        clone = super().copy_for_simulation()
        clone.rewarded_player = list(self.rewarded_player)
        return clone

    def isValidAction(self, action: IAction) -> bool:
        """Return whether this player can still perform the level-end action."""
        if not isinstance(action,IEndLVLAction):
            return False
        
        return action.player not in self.rewarded_player
    
    def next(self, board: Board) -> type[AbcState]:
        """Return the RollDice-action phase for the newly created level."""
        from ocd_lib.state.StateRollDice import StateRollDice

        return StateRollDice

    def after_action_execution(self, board: Board, action: IAction):
        """Record the player after a valid level-end action is completed."""
        if not isinstance(action,IEndLVLAction):
            return
        
        self.rewarded_player.append(action.player)

        super().after_action_execution(board, action)