import pytest
from actions.AttackAction import AttackAction
from actions.errors.MonsterNotExiste import MonsterNotExiste
from actions.errors.NotEnoughAttack import NotEnoughAttack
from actions.errors.NotInRange import NotInRange
from actions.errors.PlayerNotAlive import PlayerNotAlive
from actions.errors.PlayerNotExiste import PlayerNotExiste
from models.board.Map import Map
from models.entities.AbcEntity import AbcEntity
from models.entities.AbcPlayer import AbcPlayer
from utils.create_map import close_player_map, far_player_map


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
    
