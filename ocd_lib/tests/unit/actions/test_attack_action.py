import pytest
from utils.create_map import close_player_map, far_player_map

from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.errors.MonsterNotExiste import MonsterNotExiste
from ocd_lib.actions.errors.NotEnoughAttack import NotEnoughAttack
from ocd_lib.actions.errors.NotInRange import NotInRange
from ocd_lib.actions.errors.PlayerNotAlive import PlayerNotAlive
from ocd_lib.actions.errors.PlayerNotExiste import PlayerNotExiste
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


def test_nominal() -> None:
    map: Map = close_player_map()
    monster: AbcEntity = map.monsters[0]
    old_monster_hp: int = monster.hp
    player: AbcPlayer = map.players[0]
    old_player_attack: int = player.attack_total

    action: AttackAction = AttackAction(0, 0)
    action.execute(map)

    assert monster.hp == old_monster_hp - 1
    assert player.attack_total == old_player_attack - monster.defense


@pytest.mark.parametrize(
    ("index"),
    [10, -1],
)
def test_error_player_not_in_list(index: int) -> None:
    map: Map = close_player_map()

    with pytest.raises(PlayerNotExiste) as error:
        AttackAction(index, 0).execute(map)
    assert error.value.get_info() == f"Player {index} not in list"


@pytest.mark.parametrize(
    ("index"),
    [10, -1],
)
def test_error_monster_not_in_list(index: int) -> None:
    map: Map = close_player_map()

    with pytest.raises(MonsterNotExiste) as error:
        AttackAction(0, index).execute(map)
    assert error.value.get_info() == f"Monster {index} not in list"


def test_error_player_not_alive() -> None:
    map: Map = close_player_map()
    player: AbcPlayer = map.players[0]
    player.hp = 0

    with pytest.raises(PlayerNotAlive) as error:
        AttackAction(0, 0).execute(map)
    assert error.value.get_info() == "Player 0 is not alive anymore"


def test_error_not_in_range() -> None:
    map: Map = far_player_map()

    with pytest.raises(NotInRange) as error:
        AttackAction(0, 0).execute(map)
    assert error.value.get_info() == "Monster 0 not in range"


def test_error_not_enough_attack() -> None:
    map: Map = close_player_map()
    monster: AbcEntity = map.monsters[0]
    monster.defense = 10

    with pytest.raises(NotEnoughAttack) as error:
        AttackAction(0, 0).execute(map)
    assert error.value.get_info() == "Player 0 have less than 10 requierd"
    


def test_attack_points_come_from_the_assigned_dice_and_are_spent() -> None:
    map: Map = close_player_map()
    monster: AbcEntity = map.monsters[0]
    monster.defense = 3
    player: AbcPlayer = map.players[0]
    old_monster_hp: int = monster.hp

    with pytest.raises(NotEnoughAttack):
        AttackAction(0, 0).execute(map)

    player.dices = (1, 6, 1)
    AssignDiceAction(0, 0, 1, 2).execute(map)  # attack_total = 1 + 6
    AttackAction(0, 0).execute(map)
    AttackAction(0, 0).execute(map)

    assert monster.hp == old_monster_hp - 2
    assert player.attack_total == 1
    with pytest.raises(NotEnoughAttack):
        AttackAction(0, 0).execute(map)
