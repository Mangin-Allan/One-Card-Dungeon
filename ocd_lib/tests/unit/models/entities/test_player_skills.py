from collections.abc import Callable

import pytest
from ocd_lib.actions.player_actions.BarbarianAction import BarbarianAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.player_actions.WitchAction import WitchAction
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.playerType.Barbarian import Barbarian
from ocd_lib.models.entities.playerType.Paladin import Paladin
from ocd_lib.models.entities.playerType.Player_base import PlayerBase
from ocd_lib.models.entities.playerType.Ranger import Ranger
from ocd_lib.models.entities.playerType.Witch import Witch


@pytest.mark.parametrize(
    ("player_class", "name", "action_class"),
    [
        (Barbarian, "Barbarian", BarbarianAction),
        (Ranger, "Ranger", RangerAction),
        (Witch, "Witch", WitchAction),
    ],
)
def test_each_player_type_has_its_name_and_skill_action(
    player_class: Callable[..., AbcPlayer], name: str, action_class: type
):
    player = player_class(10, 10, 1, 1, 1, 1, 0, 0, 1, 1, 1)

    skill = player.skill(1)

    assert player.name == name
    assert isinstance(skill, action_class)
    assert skill.player == 1


@pytest.mark.parametrize(
    ("player_class", "name"),
    [
        (PlayerBase, "PlayerBase"),
        (Paladin, "Paladin"),  # not implemented yet
    ],
)
def test_players_without_skill(player_class: Callable[..., AbcPlayer], name: str):
    player = player_class(10, 10, 1, 1, 1, 1, 0, 0, 1, 1, 1)

    assert player.name == name
    assert player.skill(0) is None


def test_the_end_of_a_turn_resets_the_points_to_the_base_stats():
    player = PlayerBase(10, 10, 1, 2, 3, 4, 0, 0, 5, 6, 7)
    player.range_total = 9

    player.endTurn()

    assert (player.move_total, player.attack_total, player.defense_total, player.range_total) == (1, 2, 3, 4)
