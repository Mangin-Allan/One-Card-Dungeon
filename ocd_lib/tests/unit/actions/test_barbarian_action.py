import pytest
from ocd_lib.actions.errors.NotAtOneHp import NotAtOneHp
from ocd_lib.actions.errors.SkillNotAvailable import SkillNotAvailable
from ocd_lib.actions.player_actions.BarbarianAction import BarbarianAction
from ocd_lib.models.entities.playerType.Barbarian import Barbarian
from pytest_mock import MockerFixture
from utils.create_map import sample_map


def test_barbarian_rerolls_all_energy_dice_at_one_hp(mocker: MockerFixture):
    game_map = sample_map()
    player = Barbarian(1, 10, 1, 1, 1, 1, 0, 0, 1, 1, 1)
    game_map.players[0] = player
    player.dices = (1, 2, 3)
    mocker.patch(
        "ocd_lib.actions.player_actions.BarbarianAction.randint",
        side_effect=(4, 5, 6),
    )

    BarbarianAction(0).execute(game_map)

    assert player.dices == (4, 5, 6)
    assert player.skill_available is False


def test_barbarian_cannot_use_skill_above_one_hp():
    game_map = sample_map()
    game_map.players[0] = Barbarian(2, 10, 1, 1, 1, 1, 0, 0, 1, 1, 1)

    with pytest.raises(NotAtOneHp):
        BarbarianAction(0).execute(game_map)


def test_barbarian_can_use_skill_once_per_turn():
    game_map = sample_map()
    player = Barbarian(1, 10, 1, 1, 1, 1, 0, 0, 1, 1, 1)
    game_map.players[0] = player
    action = BarbarianAction(0)

    action.execute(game_map)

    with pytest.raises(SkillNotAvailable):
        action.execute(game_map)

    player.endTurn()
    action.execute(game_map)
