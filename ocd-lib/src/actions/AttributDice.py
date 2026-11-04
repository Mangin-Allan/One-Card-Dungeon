from interfaces.IAction import IAction
from models.board.Map import Map


class AttributDice(IAction):
    def __init__(self, player: int, move_dice_index: int, attack_dice_index: int, defense_dice_index: int):
        self.player = player
        self.move_dice_index = move_dice_index
        self.attack_dice_index = attack_dice_index
        self.defense_dice_index = defense_dice_index

    def execute(self, map: Map) -> None:
        player = map.players[self.player]

        player.move_total = player.move + player.dices[self.move_dice_index]
        player.attack_total = player.attack + player.dices[self.attack_dice_index]
        player.defense_total = player.defense + player.dices[self.defense_dice_index]