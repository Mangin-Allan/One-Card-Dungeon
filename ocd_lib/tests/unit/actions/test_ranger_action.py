from ctypes import ArgumentError

import pytest
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.errors.SkillNotAvailable import SkillNotAvailable
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.models.entities.playerType.Ranger import Ranger
from utils.create_map import sample_map


def test_ranger_assigns_one_energy_die_to_range_instead_of_move():
    game_map = sample_map()
    player = Ranger(10, 10, 1, 1, 1, 2, 0, 0, 1, 1, 1)
    game_map.players[0] = player
    player.dices = (4, 5, 6)

    RangerAction(0, energy_dice_index=0).execute(game_map)
    AssignDiceAction(0, None, 1, 2).execute(game_map)

    assert player.range_total == 6
    assert player.move_total == player.move
    assert player.attack_total == player.attack + player.dices[1]
    assert player.defense_total == player.defense + player.dices[2]


def test_ranger_can_use_skill_once_per_level():
    game_map = sample_map()
    player = Ranger(10, 10, 1, 1, 2, 3, 0, 0, 1, 1, 1)
    game_map.players[0] = player
    action = RangerAction(0)

    action.execute(game_map)

    with pytest.raises(SkillNotAvailable):
        action.execute(game_map)

    player.endLvl()
    action.execute(game_map)


def test_the_extra_range_lasts_one_turn():
    game_map = sample_map()
    player = Ranger(10, 10, 1, 1, 1, 2, 0, 0, 1, 1, 1)
    game_map.players[0] = player
    player.dices = (4, 5, 6)
    RangerAction(0, 0).execute(game_map)

    player.endTurn()

    assert player.range_total == player.range


@pytest.mark.parametrize("index", [-1, 3])
def test_ranger_die_index_must_be_between_0_and_2(index: int):
    with pytest.raises(ArgumentError):
        RangerAction(0, index)
