import pytest
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.errors.MoveNotValid import MoveNotValid
from ocd_lib.actions.errors.PlayerNotExiste import PlayerNotExiste
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from utils.create_map import close_player_map, far_player_map


def test_nominal() -> None:
    map: Map = far_player_map()
    player: AbcPlayer = map.players[0]
    initial_move: int = player.move_total

    action: MoveAction = MoveAction(0, 2, 1)
    action.execute(map)

    assert player.posx == 2
    assert player.posy == 1
    assert player.move_total == initial_move - 2


@pytest.mark.parametrize(
    ("index"),
    [10, -1],
)
def test_error_player_not_in_list(index: int) -> None:
    map: Map = far_player_map()

    with pytest.raises(PlayerNotExiste) as error:
        MoveAction(index, 1, 2).execute(map)
    assert error.value.get_info() == f"Player {index} not in list"


def test_error_move_out_bound() -> None:
    map: Map = far_player_map()
    player: AbcPlayer = map.players[0]

    with pytest.raises(MoveNotValid) as error:
        MoveAction(0, 3, 1).execute(map)
    assert error.value.get_info() == "Move of player 0 to (3,1) not valid"
    assert player.posx == 2
    assert player.posy == 0


def test_error_not_enough_move() -> None:
    map: Map = far_player_map()
    player: AbcPlayer = map.players[0]

    with pytest.raises(MoveNotValid) as error:
        MoveAction(0, 2, 2).execute(map)
    assert error.value.get_info() == "Move of player 0 to (2,2) not valid"
    assert player.posx == 2
    assert player.posy == 0


def test_error_move_to_wall() -> None:
    map: Map = close_player_map()
    player: AbcPlayer = map.players[0]

    with pytest.raises(MoveNotValid) as error:
        MoveAction(0, 1, 1).execute(map)
    assert error.value.get_info() == "Move of player 0 to (1,1) not valid"
    assert player.posx == 1
    assert player.posy == 0


def test_error_move_to_monster() -> None:
    map: Map = close_player_map()
    player: AbcPlayer = map.players[0]

    with pytest.raises(MoveNotValid) as error:
        MoveAction(0, 0, 0).execute(map)
    assert error.value.get_info() == "Move of player 0 to (0,0) not valid"
    assert player.posx == 1
    assert player.posy == 0


def test_move_too_far_becomes_valid_once_the_dice_are_assigned() -> None:
    map: Map = far_player_map()
    player: AbcPlayer = map.players[0]

    with pytest.raises(MoveNotValid):
        MoveAction(0, 2, 2).execute(map)

    player.dices = (5, 1, 1)
    AssignDiceAction(0, 0, 1, 2).execute(map)
    MoveAction(0, 2, 2).execute(map)

    assert player.posx == 2
    assert player.posy == 2
