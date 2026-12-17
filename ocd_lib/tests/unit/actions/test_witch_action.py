import pytest
from ocd_lib.actions.errors.SkillNotAvailable import SkillNotAvailable
from ocd_lib.actions.player_actions.WitchAction import WitchAction
from ocd_lib.models.entities.playerType.Witch import Witch
from pytest_mock import MockerFixture
from utils.create_map import sample_map


def test_witch_rerolls_all_energy_dice(mocker: MockerFixture):
    game_map = sample_map()
    player = Witch(10, 10, 1, 1, 1, 1, 0, 0, 1, 1, 1)
    game_map.players[0] = player
    player.dices = (1, 2, 3)
    mocker.patch(
        "ocd_lib.actions.player_actions.WitchAction.randint",
        side_effect=(4, 5, 6),
    )

    WitchAction(0).execute(game_map)

    assert player.dices == (4, 5, 6)
    assert player.skill_available is False


def test_witch_can_use_skill_once_per_level():
    game_map = sample_map()
    player = Witch(10, 10, 1, 1, 1, 1, 0, 0, 1, 1, 1)
    game_map.players[0] = player
    action = WitchAction(0)

    action.execute(game_map)

    with pytest.raises(SkillNotAvailable):
        action.execute(game_map)

    player.endTurn()  # a new turn is not enough
    with pytest.raises(SkillNotAvailable):
        action.execute(game_map)

    player.endLvl()
    action.execute(game_map)
