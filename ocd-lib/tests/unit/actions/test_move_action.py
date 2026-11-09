from typing import cast

import pytest
from actions.errors.MoveNotValid import MoveNotValid
from actions.errors.PlayerNotExiste import PlayerNotExiste
from actions.MoveAction import MoveAction
from interfaces.IActionError import IActionError
from models.board.Map import Map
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
    map: Map = far_player_map()
    player: AbcPlayer = map.players[0]

    callbacks: dict[str, MockType] = {
        "player_not_existe": mocker.Mock(),
        "move_not_valid": mocker.Mock(),
    }

    action: MoveAction = MoveAction(0, 2, 1, **callbacks)
    action.execute(map)

    for callback in callbacks.values():
        callback.assert_not_called()
    assert player.posx == 2
    assert player.posy == 1


@pytest.mark.parametrize(
    ("index"),
    [10, -1],
)
def test_error_player_not_in_list(mocker: MockerFixture, index: int) -> None:
    map: Map = far_player_map()

    callback: MockType = mocker.Mock()

    action: MoveAction = MoveAction(index, 1, 2, player_not_existe=callback)
    action.execute(map)

    assert_error(callback, PlayerNotExiste, f"Player {index} not in list")


def test_error_move_out_bound(mocker: MockerFixture) -> None:
    map: Map = far_player_map()
    player: AbcPlayer = map.players[0]

    callback: MockType = mocker.Mock()

    action: MoveAction = MoveAction(0, 3, 1, move_not_valid=callback)
    action.execute(map)

    assert_error(callback, MoveNotValid, "Move of player 0 to (3,1) not valid")
    assert player.posx == 2
    assert player.posy == 0


def test_error_not_enough_move(mocker: MockerFixture) -> None:
    map: Map = far_player_map()
    player: AbcPlayer = map.players[0]

    callback: MockType = mocker.Mock()

    action: MoveAction = MoveAction(0, 2, 2, move_not_valid=callback)
    action.execute(map)

    assert_error(callback, MoveNotValid, "Move of player 0 to (2,2) not valid")
    assert player.posx == 2
    assert player.posy == 0


def test_error_move_to_wall(mocker: MockerFixture) -> None:
    map: Map = close_player_map()
    player: AbcPlayer = map.players[0]

    callback: MockType = mocker.Mock()

    action: MoveAction = MoveAction(0, 1, 1, move_not_valid=callback)
    action.execute(map)

    assert_error(callback, MoveNotValid, "Move of player 0 to (1,1) not valid")
    assert player.posx == 1
    assert player.posy == 0


def test_error_move_to_monster(mocker: MockerFixture) -> None:
    map: Map = close_player_map()
    player: AbcPlayer = map.players[0]

    callback: MockType = mocker.Mock()

    action: MoveAction = MoveAction(0, 0, 0, move_not_valid=callback)
    action.execute(map)

    assert_error(callback, MoveNotValid, "Move of player 0 to (0,0) not valid")
    assert player.posx == 1
    assert player.posy == 0
