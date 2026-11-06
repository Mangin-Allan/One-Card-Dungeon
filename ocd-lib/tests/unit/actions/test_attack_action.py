from actions.AttackAction import AttackAction
from utils.create_map import close_player_map, far_player_map
from pytest_mock import MockerFixture
import pytest




def test_nominal(mocker: MockerFixture):
    map = close_player_map()
    monster = map.monsters[0]
    old_monster_hp = monster.hp
    player = map.players[0]
    old_player_attack = player.attack_total

    mock_callback = mocker.Mock()

    action = AttackAction(0,0,mock_callback)
    action.execute(map)

    mock_callback.assert_not_called()
    assert monster.hp == old_monster_hp - 1
    assert player.attack_total == old_player_attack - monster.defense


@pytest.mark.parametrize(
        ("index"),
        [(10),-1]
)
def test_error_player_not_in_list(mocker: MockerFixture, index: int):
    map = close_player_map()

    mock_callback = mocker.Mock()

    action = AttackAction(index,0,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()


@pytest.mark.parametrize(
        ("index"),
        [(10),-1]
)
def test_error_monster_not_in_list(mocker: MockerFixture, index: int):
    map = close_player_map()
    monster = map.monsters[0]
    old_monster_hp = monster.hp
    player = map.players[0]
    old_player_attack = player.attack_total

    mock_callback = mocker.Mock()

    action = AttackAction(0,10,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()
    assert monster.hp == old_monster_hp
    assert player.attack_total == old_player_attack


def test_nominal_not_enough_hp(mocker: MockerFixture):
    map = close_player_map()
    monster = map.monsters[0]
    old_monster_hp = monster.hp
    player = map.players[0]
    player.hp = 0
    old_player_attack = player.attack_total

    mock_callback = mocker.Mock()

    action = AttackAction(0,0,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()
    assert monster.hp == old_monster_hp
    assert player.attack_total == old_player_attack


def test_error_not_in_range(mocker: MockerFixture):
    map = far_player_map()
    monster = map.monsters[0]
    old_monster_hp = monster.hp
    player = map.players[0]
    old_player_attack = player.attack_total

    mock_callback = mocker.Mock()

    action = AttackAction(0,0,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()
    assert monster.hp == old_monster_hp
    assert player.attack_total == old_player_attack
    


def test_error_not_enough_attack(mocker: MockerFixture):
    map = close_player_map()
    monster = map.monsters[0]
    monster.defense = 10
    old_monster_hp = monster.hp
    player = map.players[0]
    old_player_attack = player.attack_total

    mock_callback = mocker.Mock()

    action = AttackAction(0,0,mock_callback)
    action.execute(map)

    mock_callback.assert_called_once()
    assert monster.hp == old_monster_hp
    assert player.attack_total == old_player_attack
    

