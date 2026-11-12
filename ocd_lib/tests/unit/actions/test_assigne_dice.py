from ctypes import ArgumentError

import pytest
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from utils.create_map import sample_map


@pytest.mark.parametrize(
        ("dices","assign"),
        [
            ((2,4,5),(0,1,2)),
            ((2,4,5),(2,0,1)),
            ((1,6,6),(0,1,2)),
            ((6,1,6),(0,1,2)),
            ((6,6,1),(0,1,2)),
        ]
)
def test_assigne_dice(dices: tuple[int,int,int], assign: tuple[int,int,int]):
    map = sample_map()
    player = map.players[0]

    player.dices = dices
    
    action = AssignDiceAction(0,assign[0],assign[1],assign[2])
    action.execute(map)

    assert player.move_total == player.move + dices[assign[0]]
    assert player.attack_total == player.attack + dices[assign[1]]
    assert player.defense_total == player.defense + dices[assign[2]]
    


@pytest.mark.parametrize(
        ("dices","assign"),
        [
            ((2,4,5),(5,0,1)),
            ((2,4,5),(0,5,1)),
            ((1,6,6),(0,1,5)),
            ((6,1,6),(-1,1,2)),
            ((6,6,1),(0,-1,2)),
            ((6,6,1),(0,1,-1)),
        ]
)
def test_assigne_dice_out_bound(dices: tuple[int,int,int], assign: tuple[int,int,int]):
    map = sample_map()
    player = map.players[0]

    player.dices = dices
    
    
    with pytest.raises(ArgumentError):
        AssignDiceAction(0,assign[0],assign[1],assign[2])


@pytest.mark.parametrize(
        ("dices","assign"),
        [
            ((2,4,5),(0,0,1)),
            ((2,4,5),(0,0,0)),
            ((2,4,5),(1,0,0)),
        ]
)
def test_assigne_dice_same_index(dices: tuple[int,int,int], assign: tuple[int,int,int]):
    map = sample_map()
    player = map.players[0]

    player.dices = dices
    
    
    with pytest.raises(ArgumentError):
        AssignDiceAction(0,assign[0],assign[1],assign[2])

    
    