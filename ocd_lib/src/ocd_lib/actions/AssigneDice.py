from ctypes import ArgumentError

from ocd_lib.interfaces.IAssigneDiceAction import IAssigneDiceAction
from ocd_lib.models.board.Map import Map


class AssigneDice(IAssigneDiceAction):
    def __init__(self, player: int, move_dice_index: int, attack_dice_index: int, defense_dice_index: int):
        if move_dice_index < 0 or move_dice_index > 2:
            raise ArgumentError("Index for move should be betwin 0 and 2")
        
        if attack_dice_index < 0 or attack_dice_index > 2:
            raise ArgumentError("Index for attack should be betwin 0 and 2")
        
        if defense_dice_index < 0 or defense_dice_index > 2:
            raise ArgumentError("Index for defense should be betwin 0 and 2")
        

        if len({move_dice_index,attack_dice_index,defense_dice_index}) != 3:
            raise ArgumentError("Can't have multiple time the same index")

        self.player = player
        self.move_dice_index = move_dice_index
        self.attack_dice_index = attack_dice_index
        self.defense_dice_index = defense_dice_index

    def execute(self, map: Map) -> None:
        player = map.players[self.player]

        player.move_total = player.move + player.dices[self.move_dice_index]
        player.attack_total = player.attack + player.dices[self.attack_dice_index]
        player.defense_total = player.defense + player.dices[self.defense_dice_index]