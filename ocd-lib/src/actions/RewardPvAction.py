from interfaces.IAction import IAction
from models.board.Board import Board


class RewardPvAction(IAction):
    """
    Reward the player by filling up his pv

    Attributes:
        player (int): The index of the player on which to fill up the pv.

    Methods:
        execute(self, board: Board) -> None:
            Apply the modification to the board.    
    """
    def __init__(self,player: int) -> None:
        """
        Create an action that will fill up the pv of the selected player.

        Args:
            player (int): The index of the player on which to fill up the pv.
        """
        super().__init__()

        self.player = player
    
    def execute(self, board: Board):
        """
        Apply the modification to the board.

        Args:
            board (Board): The board on which to apply the modifications.
        """
        board.players[self.player].pv = board.players[self.player].max_pv