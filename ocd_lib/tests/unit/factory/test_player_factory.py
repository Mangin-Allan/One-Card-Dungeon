from typing import Any

import pytest
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.models.entities.playerType.Barbarian import Barbarian
from ocd_lib.models.entities.playerType.Paladin import Paladin
from ocd_lib.models.entities.playerType.Player_base import PlayerBase
from ocd_lib.models.entities.playerType.Ranger import Ranger
from ocd_lib.models.entities.playerType.Witch import Witch


def player_data(name: str = "Barbarian") -> dict[str, Any]:
    return {
        "name": name, "hp": 20, "max_hp": 20, "move": 3, "attack": 4, "defense": 2, "range": 1,
        "posx": 1, "posy": 2, "move_total": 3, "attack_total": 4, "defense_total": 2,
    }


@pytest.mark.parametrize(
    ("name", "player_class"),
    [
        ("Barbarian", Barbarian),
        ("Paladin", Paladin),
        ("Ranger", Ranger),
        ("Witch", Witch),
        ("PlayerBase", PlayerBase),
    ],
)
def test_create_builds_the_class_matching_the_name(name: str, player_class: type):
    player = PlayerFactory.create(player_data(name))

    assert isinstance(player, player_class)
    assert (player.hp, player.max_hp, player.posx, player.posy) == (20, 20, 1, 2)


@pytest.mark.parametrize("data", [None, [], "Barbarian", 3])
def test_create_rejects_data_that_is_not_an_object(data: object):
    with pytest.raises(TypeError):
        PlayerFactory.create(data)


@pytest.mark.parametrize("name", [None, 3, ["Barbarian"]])
def test_create_rejects_a_name_that_is_not_a_string(name: object):
    data = player_data()
    data["name"] = name

    with pytest.raises(TypeError):
        PlayerFactory.create(data)


def test_create_rejects_an_unknown_player_type():
    with pytest.raises(ValueError, match="Dragon"):
        PlayerFactory.create(player_data("Dragon"))


def test_create_names_the_missing_field():
    data = player_data()
    del data["defense_total"]

    with pytest.raises(TypeError, match="defense_total"):
        PlayerFactory.create(data)


def test_create_keeps_whether_the_skill_was_used():
    assert PlayerFactory.create(player_data()).skill_available
    assert not PlayerFactory.create({**player_data(), "skill_available": False}).skill_available


def test_create_rejects_a_skill_available_that_is_not_a_boolean():
    with pytest.raises(TypeError):
        PlayerFactory.create({**player_data(), "skill_available": "yes"})
