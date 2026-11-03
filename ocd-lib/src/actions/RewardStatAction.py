from actions.IAction import IAction
from models.board.Board import Board
from models.entities.AbcPlayer import AbcPlayer


class RewardStatAction(IAction):
    def __init__(self, player: int, range: int, attack: int, defense: int, move: int):
        super().__init__()

        self.player = player
        self.range = range
        self.attack = attack
        self.defense = defense
        self.move = move
    


    def execute(self, board: Board):
        player: AbcPlayer = board.players[self.player]

        player.range += self.range
        player.attack += self.attack
        player.defense += self.defense
        player.move += self.move