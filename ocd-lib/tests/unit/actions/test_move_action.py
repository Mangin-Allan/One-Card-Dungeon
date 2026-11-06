from pytest_mock import MockerFixture
from actions.MoveAction import MoveAction
from utils.create_map import close_player_map, far_player_map
import pytest
from pytest_mock import MockerFixture
from utils.create_map import close_player_map, far_player_map


def test_nominal(mocker: MockerFixture):
    map = far_player_map()
    player = map.players[0]

    mock_callback = mocker.Mock()
    
    action = MoveAction(0,2,1,mock_callback)
    action.execute(map)

    mock_callback.assert_not_called()
    assert player.posx == 2
    assert player.posy == 1


@pytest.mark.parametrize(
        ("index"),
        [(10),-1]
)
def test_error_player_not_in_list(mocker: MockerFixture, index: int):
    map = far_player_map()

    mock_callback = mocker.Mock()
    
    action = MoveAction(index,1,2,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()


def test_error_move_out_bound(mocker: MockerFixture):
    map = far_player_map()
    player = map.players[0]

    mock_callback = mocker.Mock()
    
    action = MoveAction(0,3,1,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()
    assert player.posx == 2
    assert player.posy == 0


def test_error_not_enough_move(mocker: MockerFixture):
    map = far_player_map()
    player = map.players[0]

    mock_callback = mocker.Mock()
    
    action = MoveAction(0,2,2,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()
    assert player.posx == 2
    assert player.posy == 0


def test_error_move_to_wall(mocker: MockerFixture):
    map = close_player_map()
    player = map.players[0]

    mock_callback = mocker.Mock()
    
    action = MoveAction(0,1,1,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()
    assert player.posx == 1
    assert player.posy == 0


def test_error_move_to_monster(mocker: MockerFixture):
    map = close_player_map()
    player = map.players[0]

    mock_callback = mocker.Mock()
    
    action = MoveAction(0,0,0,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()
    assert player.posx == 1
    assert player.posy == 0

