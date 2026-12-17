from fakes.GameScenes import (
    build_game,
    build_game_manager,
    build_multiplayer_game_manager,
)
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


def test_the_panels_read_the_monster_and_the_player() -> None:
    vm = GameViewModel(build_game_manager())
    info, monster, player = vm.info, vm.context.monster, vm.context.player

    assert info.monster_name == "Goblin"
    assert info.turn_number == 1
    assert info.grid_size == (3, 3)
    assert info.monster_stats == (monster.move, monster.attack, monster.defense, monster.range)
    assert info.player_stats.move == player.move_total
    assert info.player_dice == (0, 0, 0)


# --- help zones -------------------------------------------------------------------


def test_the_move_zone_is_empty_before_the_dice_are_assigned() -> None:
    _, vm = build_game(StateAssignDice)

    assert vm.info.move_zone == frozenset()


def test_the_move_zone_holds_the_tiles_reachable_with_the_move_points() -> None:
    _, vm = build_game(StatePlayer)  # player at (0, 0) with 4 move points, wall at (1, 1)

    assert vm.info.move_zone == {(1, 0), (0, 1), (2, 0), (0, 2)}


def test_the_move_zone_shrinks_after_a_move() -> None:
    _, vm = build_game(StatePlayer)

    vm.turn.move_player(1, 0)  # 2 of the 4 move points

    assert vm.info.move_zone == {(0, 0), (2, 0)}


def build_attack_scene() -> GameViewModel:
    """The player at (1, 2), next to the monster at (2, 2), with enough attack to hit it."""
    gm, vm = build_game(StatePlayer)
    player = gm.map.players[0]
    player.posx, player.posy, player.attack_total = 1, 2, 3
    return vm


def test_both_zones_are_shown_from_the_start_of_the_turn() -> None:
    info = build_attack_scene().info

    assert not info.zones_hidden
    assert info.attack_zone == {(2, 2)}
    assert info.move_zone != frozenset()


def test_hidden_zones_are_empty() -> None:
    info = build_attack_scene().info

    info.toggle_zones()

    assert info.attack_zone == frozenset()
    assert info.move_zone == frozenset()
    assert info.attackable_monsters() == {(2, 2)}  # the monster can still be attacked


def test_only_the_monsters_in_range_are_in_the_attack_zone() -> None:
    vm = build_attack_scene()
    vm.context.player.posx, vm.context.player.posy = 0, 0  # far from the monster

    assert vm.info.attack_zone == frozenset()


def test_a_monster_in_range_is_not_in_the_attack_zone_without_enough_attack() -> None:
    vm = build_attack_scene()
    vm.context.monster.defense = 4  # the player has 3 attack points

    assert vm.info.attack_zone == frozenset()


def test_get_monster_at_finds_the_live_monster_of_a_tile() -> None:
    vm = GameViewModel(build_game_manager())

    assert vm.info.get_monster_at(2, 2) == 0
    assert vm.info.get_monster_at(0, 0) is None
    vm.context.monster.hp = 0
    assert vm.info.get_monster_at(2, 2) is None


# --- names --------------------------------------------------------------------


def test_the_partner_is_named_by_the_game_server_and_not_by_the_lobby_party() -> None:
    gm = build_multiplayer_game_manager(StateRollDice)
    gm.pseudos = ["Mind", "Dorian"]
    vm = GameViewModel(gm)  # player 2: Dorian

    # The lobby party may be a solo one again (lobby connection cut): it is not used.
    assert vm.info.partner_name == "Mind"
    gm.index = 0
    vm.context.player_index = 0
    assert vm.info.partner_name == "Dorian"


def test_the_partner_is_named_by_their_class_before_the_server_sends_the_pseudos() -> None:
    vm = GameViewModel(build_multiplayer_game_manager(StateRollDice))
    partner = vm.context.partner

    assert partner is not None
    assert vm.info.partner_name == str(getattr(partner, "name", type(partner).__name__))


def test_the_panel_of_the_player_shows_their_pseudo_sent_by_the_game_server() -> None:
    gm = build_multiplayer_game_manager(StateRollDice)
    gm.pseudos = ["Mind", "Dorian"]

    assert GameViewModel(gm).info.player_name == "Dorian"  # player 2


def test_the_panel_of_a_solo_player_shows_the_pseudo_of_the_account() -> None:
    assert GameViewModel(build_game_manager()).info.player_name == "testplayer"
