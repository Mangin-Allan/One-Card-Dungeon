from collections.abc import Callable

import pytest
from models.entities.AbcPlayer import AbcPlayer
from models.entities.playerType.Barbarian import Barbarian
from models.entities.playerType.Paladin import Paladin
from models.entities.playerType.Player_base import PlayerBase
from models.entities.playerType.Ranger import Ranger
from models.entities.playerType.Witch import Witch


@pytest.mark.parametrize(
    ("player_class", "name"),
    [
        (Barbarian, "Barbarian"),
        (Paladin, "Paladin"),
        (Ranger, "Ranger"),
        (Witch, "Witch"),
        (PlayerBase, "PlayerBase"),
    ],
)
def test_each_player_type_has_its_name_and_no_skill_yet(player_class: Callable[..., AbcPlayer], name: str):
    player = player_class(10, 10, 1, 1, 1, 1, 0, 0, 1, 1, 1)

    assert player.name == name
    assert player.skill() is None
