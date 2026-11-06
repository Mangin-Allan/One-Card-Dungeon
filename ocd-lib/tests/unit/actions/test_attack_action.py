from typing import cast

import pytest
from actions.AttackAction import AttackAction
from actions.errors.MonsterNotExiste import MonsterNotExiste
from actions.errors.NotEnoughAttack import NotEnoughAttack
from actions.errors.NotInRange import NotInRange
from actions.errors.PlayerNotAlive import PlayerNotAlive
from actions.errors.PlayerNotExiste import PlayerNotExiste
from interfaces.IActionError import IActionError
from models.board.Map import Map
from models.entities.AbcEntity import AbcEntity
from models.entities.AbcPlayer import AbcPlayer
from pytest_mock import MockerFixture, MockType
from utils.create_map import close_player_map, far_player_map


def assert_error(
    callback: MockType,
    error_type: type[IActionError],
    expected_info: str,
) -> None:
    callback.assert_called_once()
    assert callback.call_args is not None
    error: IActionError = cast(IActionError, callback.call_args.args[0])
    assert isinstance(error, error_type)
    assert error.get_info() == expected_info


def test_nominal(mocker: MockerFixture) -> None:
    map: Map = close_player_map()
    monster: AbcEntity = map.monsters[0]
    old_monster_hp: int = monster.hp
    player: AbcPlayer = map.players[0]
    old_player_attack: int = player.attack_total

    callbacks: dict[str, MockType] = {name: mocker.Mock() for name in (
        "player_not_existe",
        "monster_not_existe",
        "player_not_alive",
        "not_in_range",
        "not_enough_attack",
    )}

    action: AttackAction = AttackAction(0, 0, **callbacks)
    action.execute(map)

    for callback in callbacks.values():
        callback.assert_not_called()
    assert monster.hp == old_monster_hp - 1
    assert player.attack_total == old_player_attack - monster.defense


@pytest.mark.parametrize(
    ("index"),
    [10, -1],
)
def test_error_player_not_in_list(mocker: MockerFixture, index: int) -> None:
    map: Map = close_player_map()

    callback: MockType = mocker.Mock()

    action: AttackAction = AttackAction(index, 0, player_not_existe=callback)
    action.execute(map)

    assert_error(callback, PlayerNotExiste, f"Player {index} not in list")


@pytest.mark.parametrize(
    ("index"),
    [10, -1],
)
def test_error_monster_not_in_list(mocker: MockerFixture, index: int) -> None:
    map: Map = close_player_map()

    callback: MockType = mocker.Mock()

    action: AttackAction = AttackAction(0, index, monster_not_existe=callback)
    action.execute(map)

    assert_error(callback, MonsterNotExiste, f"Monster {index} not in list")


def test_error_player_not_alive(mocker: MockerFixture) -> None:
    map: Map = close_player_map()
    player: AbcPlayer = map.players[0]
    player.hp = 0

    callback: MockType = mocker.Mock()

    action: AttackAction = AttackAction(0, 0, player_not_alive=callback)
    action.execute(map)

    assert_error(callback, PlayerNotAlive, "Player 0 is not alive anymore")


def test_error_not_in_range(mocker: MockerFixture) -> None:
    map: Map = far_player_map()

    callback: MockType = mocker.Mock()

    action: AttackAction = AttackAction(0, 0, not_in_range=callback)
    action.execute(map)

    assert_error(callback, NotInRange, "Monster 0 not in range")


def test_error_not_enough_attack(mocker: MockerFixture) -> None:
    map: Map = close_player_map()
    monster: AbcEntity = map.monsters[0]
    monster.defense = 10

    callback: MockType = mocker.Mock()

    action: AttackAction = AttackAction(0, 0, not_enough_attack=callback)
    action.execute(map)

    assert_error(callback, NotEnoughAttack, "Player 0 have less than 10 requierd")
    
