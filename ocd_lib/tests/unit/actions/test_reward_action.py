import pytest
from utils.create_map import sample_map

from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


@pytest.mark.parametrize(
    ("player","range","attack","defense","move"),
    [
        (0,1,0,0,0),
        (0,0,1,0,0),
        (0,0,0,1,0),
        (0,0,0,0,1),
        (0,2,0,0,0),
        (1,1,0,0,0),
    ]
)
def test_add_stat(player: int,range: int,attack: int,defense: int,move: int):
    map: Map = sample_map()
    current_player: AbcPlayer = map.players[player].model_copy()
    action: IAction = RewardStatAction(
        player=player,
        range=range,
        attack=attack,
        defense=defense,
        move=move
    )

    action.execute(map)

    assert map.players[player].attack == current_player.attack + attack
    assert map.players[player].defense == current_player.defense + defense
    assert map.players[player].range == current_player.range + range
    assert map.players[player].move == current_player.move + move


@pytest.mark.parametrize(
    ("player","base_hp"),
    [
        (0,6),
        (0,3),
        (1,6),
        (1,3)
    ]
)
def test_add_hp(player: int, base_hp: int):
    map: Map = sample_map()
    map.players[player].hp = base_hp
    current_player: AbcPlayer = map.players[player].model_copy()
    action: IAction = RewardHpAction(
        player=player
    )

    action.execute(map)

    assert map.players[player].hp == current_player.max_hp