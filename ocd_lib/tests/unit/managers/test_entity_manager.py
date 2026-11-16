import pytest
from utils.ascii_map import make_monster, make_player

from ocd_lib.managers.AbcEntityManager import EntityManager
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager


@pytest.mark.parametrize("manager", [PlayerManager(), MonsterManager()])
def test_both_managers_are_entity_managers(manager: EntityManager):
    assert isinstance(manager, EntityManager)


@pytest.mark.parametrize(
    ("damage", "defense", "expected_hp"),
    [
        (6, 2, 7),   # 6 // 2 = 3 damage
        (7, 2, 7),   # integer division: 7 // 2 = 3
        (5, 1, 5),   # no reduction
        (1, 2, 10),  # defense higher than the damage: nothing taken
        (0, 3, 10),
    ],
)
def test_take_damage_divides_the_damage_by_the_defense(damage: int, defense: int, expected_hp: int):
    player = make_player(hp=10)

    PlayerManager().takeDamage(damage, defense, player)

    assert player.hp == expected_hp


def test_take_damage_works_on_monsters():
    monster = make_monster(hp=8)

    MonsterManager().takeDamage(4, 2, monster)

    assert monster.hp == 6


def test_take_damage_rejects_a_zero_defense():
    with pytest.raises(ZeroDivisionError):
        PlayerManager().takeDamage(3, 0, make_player())
