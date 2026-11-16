
from utils.create_map import sample_map

from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.RollDiceAction import RollDiceAction


def test_defined_roll_dice():
    map = sample_map()
    player = map.players[0]
    dice_list = [
        (1,6,3),
        (2,2,6),
        (6,1,1)
    ]

    action = DefinedRollDiceAction(0,dice_list)

    for i in range(5):
        action.execute(map)
        
        assert player.dices == dice_list[i % len(dice_list)]


def test_random_roll_dice():
    map = sample_map()
    player = map.players[0]

    action = RollDiceAction(0)

    for _ in range(100):
        action.execute(map)

        assert player.dices[0] >= 1 and player.dices and player.dices[0] <= 6
        assert player.dices[1] >= 1 and player.dices and player.dices[1] <= 6
        assert player.dices[2] >= 1 and player.dices and player.dices[2] <= 6
