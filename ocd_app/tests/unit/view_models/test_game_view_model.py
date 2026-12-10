from collections.abc import Callable
from ctypes import ArgumentError
from unittest.mock import Mock

import ocd_app.views.EndGameView as end_game_module
import pytest
from fakes.FakeGameManagerService import FakeGameManagerService
from fakes.FakeSaveService import FakeSaveService
from ocd_app.services.AutoSave import AutoSave
from ocd_app.services.LocalCoopGameManagerService import LocalCoopGameManagerService
from ocd_app.services.SoundEffect import SoundEffect
from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.BotSpeed import BotSpeed
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.GameViewModel import GameViewModel, WaitingButtonStatus
from ocd_app.view_models.RerollPlayerViewModel import RerollPlayerViewModel
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin


def build_sample_map() -> Map:
    tiles = [
        [Tile(True, False, True), Tile(True, False, False), Tile(True, False, False)],
        [Tile(True, False, False), Tile(False, False, False), Tile(True, False, False)],
        [Tile(True, False, False), Tile(True, False, False), Tile(True, True, False)],
    ]
    monster = Monster(5, 2, 2, 1, 1, 2, 2, "Goblin")
    player = PlayerFactory.create_default("PlayerBase")
    player.move_total = 4
    grid = Grid(tiles=tiles, monster=monster)
    return Map(grid=grid, players=[player])


def build_game_manager(current_map: Map | None = None) -> FakeGameManagerService:
    return FakeGameManagerService(build_sample_map() if current_map is None else current_map)


def test_game_view_model_initialization_and_properties() -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm)

    assert vm.monster_name == "Goblin"
    assert vm.level == 0
    assert vm.turn_number == 1
    assert vm.grid_size == (3, 3)
    assert vm.monster_stats == (vm.monster.move, vm.monster.attack, vm.monster.defense, vm.monster.range)
    assert vm.player_stats.move == vm.player.move_total
    assert vm.player_dice == (0, 0, 0)


def test_turn_number_is_preserved_when_the_game_view_model_is_recreated() -> None:
    gm, vm, _ = build_with_audio(StateMonster)
    gm.on_next = lambda: gm.set_state(StateRollDice)

    assert vm.end_turn_monster()
    assert vm.turn_number == 2
    assert GameViewModel(gm).turn_number == 2


def test_game_view_model_raises_on_invalid_board() -> None:
    gm = build_game_manager()
    gm.remove_current_map()
    with pytest.raises(ValueError, match="requires a current map"):
        GameViewModel(gm)


def test_is_state_active() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)

    assert vm.is_state_active(StatePlayer)
    assert not vm.is_state_active(StateRollDice)


def test_create_move_action() -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm)

    action = vm.create_move_action(2, 1)
    assert isinstance(action, MoveAction)
    assert action.player == 0
    assert action.new_x == 2
    assert action.new_y == 1


def test_move_player_ignored_when_not_in_state_player() -> None:
    gm = build_game_manager()
    gm.set_state(StateRollDice)
    vm = GameViewModel(gm)

    assert not vm.move_player(1, 0)
    assert gm.map.players[0].posx == 0
    assert gm.map.players[0].posy == 0


def test_move_player_during_state_player_success() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)
    initial_move = gm.map.players[0].move_total

    assert vm.move_player(1, 0)
    assert gm.map.players[0].posx == 1
    assert gm.map.players[0].posy == 0
    # Orthogonal movement costs 2 points
    assert gm.map.players[0].move_total == initial_move - 2


def test_attack_monster_during_state_player() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    player = gm.map.players[0]
    monster = gm.map.monsters[0]

    # Place player adjacent to monster (monster is at (2, 2))
    player.posx = 2
    player.posy = 1
    player.attack_total = 4
    monster.defense = 1
    monster.hp = 5

    vm = GameViewModel(gm)
    assert vm.get_monster_at(2, 2) == 0
    assert vm.get_monster_at(0, 0) is None

    assert vm.attack_monster(0)
    # Monster took damage and player attack_total is decremented by monster.defense
    assert monster.hp == 4
    assert player.attack_total == 3


def test_attack_monster_ignored_when_not_in_state_player() -> None:
    gm = build_game_manager()
    gm.set_state(StateRollDice)
    vm = GameViewModel(gm)

    assert not vm.attack_monster(0)


def test_on_grid_click_attacks_the_selected_monster_or_moves() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    player = gm.map.players[0]
    monster = gm.map.monsters[0]

    player.posx = 1
    player.posy = 2
    player.attack_total = 3
    monster.defense = 1
    monster.hp = 5
    vm = GameViewModel(gm)

    # Click on the player, then on the monster tile (2, 2): attack
    assert vm.on_grid_click(1, 2)
    assert vm.on_grid_click(2, 2)
    assert monster.hp == 4
    assert player.attack_total == 2

    # Click on empty reachable tile (0, 2) triggers move
    player.move_total = 4
    assert vm.on_grid_click(0, 2)
    assert player.posx == 0
    assert player.posy == 2
    assert player.move_total == 2


def test_move_player_during_state_player_invalid_move_returns_false() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)

    # (1, 1) is a wall tile (walkable=False)
    assert not vm.move_player(1, 1)
    assert gm.map.players[0].posx == 0
    assert gm.map.players[0].posy == 0

    # (99, 99) is out of bounds
    assert not vm.move_player(99, 99)


def full_assignment(vm: GameViewModel) -> DiceAssignmentViewModel:
    """The dice 0, 1 and 2 given to the move, the attack and the defense."""
    assignment = vm.new_dice_assignment()
    assignment.assign(0, DiceSlot.MOVE)
    assignment.assign(1, DiceSlot.ATTACK)
    assignment.assign(2, DiceSlot.DEFENSE)
    return assignment


def test_button_dedicated_methods() -> None:
    gm = build_game_manager()

    # RollDice phase
    gm.set_state(StateRollDice)
    vm = GameViewModel(gm)
    assert not vm.assign_dice(full_assignment(vm))
    assert not vm.end_turn()

    def transition_assign():
        gm.set_state(StateAssignDice)

    gm.on_next = transition_assign
    assert vm.roll_dice()
    assert isinstance(gm.executed[-1], RollDiceAction)

    # AssignDice phase
    assert not vm.roll_dice()
    assert not vm.end_turn()

    def transition_player():
        gm.set_state(StatePlayer)

    gm.on_next = transition_player
    assert vm.assign_dice(full_assignment(vm))
    assert isinstance(gm.executed[-1], AssignDiceAction)

    # StatePlayer phase (End Turn)
    assert not vm.roll_dice()
    assert not vm.assign_dice(full_assignment(vm))

    def transition_monster():
        gm.set_state(StateMonster)

    gm.on_next = transition_monster
    assert vm.end_turn()
    assert vm.is_state_active(StateMonster)


def test_buttons_return_false_when_next_does_not_change_the_state() -> None:
    # without on_next, next() keeps the same state: the action must report no change
    gm = build_game_manager()

    gm.set_state(StateRollDice)
    assert not GameViewModel(gm).roll_dice()

    gm.set_state(StateAssignDice)
    vm = GameViewModel(gm)
    assert not vm.assign_dice(full_assignment(vm))

    gm.set_state(StatePlayer)
    assert not GameViewModel(gm).end_turn()


@pytest.mark.parametrize(
    ("state_type", "expected"),
    [(StateRollDice, True), (StateAssignDice, False), (StatePlayer, False), (StateMonster, True)],
)
def test_game_can_be_saved_only_between_two_turns(state_type, expected) -> None:
    gm = build_game_manager()
    gm.set_state(state_type)
    vm = GameViewModel(gm)

    assert vm.can_save is expected


def test_save_game_creates_a_save_named_after_the_game(save_service: FakeSaveService) -> None:
    gm = FakeGameManagerService(build_sample_map(), game_id="game_3f9a1c2e")
    vm = GameViewModel(gm)

    assert vm.save_game() is True

    assert gm.save_id is not None
    summary, data = save_service.saves[gm.save_id]
    assert summary.name == "game_3f9a1c2e"
    assert data == gm.serialise()


def test_saving_the_same_game_again_replaces_its_save(save_service: FakeSaveService) -> None:
    gm = FakeGameManagerService(build_sample_map())
    vm = GameViewModel(gm)

    vm.save_game()
    first = gm.save_id
    vm.save_game()

    assert gm.save_id == first
    assert list(save_service.saves) == [first]


def test_a_dead_player_can_not_save_the_game() -> None:
    gm = build_game_manager()
    gm.set_state(StateMonster)
    gm.map.players[0].hp = 0

    assert GameViewModel(gm).can_save is False


def test_save_game_is_refused_once_the_dice_are_rolled(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)

    assert vm.save_game() is False
    assert save_service.saves == {}
    assert gm.serialise_calls == 0


def test_a_failed_save_keeps_the_game_unsaved(save_service: FakeSaveService) -> None:
    save_service.fail = True
    gm = build_game_manager()
    vm = GameViewModel(gm)

    assert vm.save_game() is False
    assert gm.save_id is None


# --- Autosave: the crash copy of the game ---------------------------------


def crash_copies(save_service: FakeSaveService) -> list[str]:
    """The JSON of the crash copies kept."""
    return [save_service.saves[save.id][1] for save in save_service.crash_copies]


def next_turn(gm: FakeGameManagerService) -> None:
    """End the turn of the monster in the fake game: a new turn starts."""

    def start_turn() -> None:
        gm.turn += 1
        gm.set_state(StateRollDice)

    gm.set_state(StateMonster)
    gm.on_next = start_turn


def test_a_game_has_a_crash_copy_from_its_first_turn(save_service: FakeSaveService) -> None:
    gm = build_game_manager()

    GameViewModel(gm)

    assert crash_copies(save_service) == [gm.serialise()]
    assert gm.crash_id == save_service.crash_copies[0].id


def test_each_new_turn_replaces_the_crash_copy(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm)
    next_turn(gm)

    # In solo, the monsters have played: rolling the dice starts the new turn.
    vm.roll_dice()

    assert len(save_service.crash_copies) == 1
    assert '"turn": 1' in crash_copies(save_service)[0]


def test_the_crash_copy_is_written_as_soon_as_the_monsters_have_played(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)

    def monsters_play() -> None:
        gm.turn += 1  # the monster killed by the player, the monsters moved...
        gm.set_state(StateMonster)

    gm.on_next = monsters_play

    assert vm.end_turn() is True

    assert '"turn": 1' in crash_copies(save_service)[0]


def test_no_crash_copy_once_the_player_is_dead(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    gm.set_state(StateMonster)
    gm.map.players[0].hp = 0

    GameViewModel(gm)

    assert save_service.crash_copies == []


def test_the_crash_copy_is_written_before_the_dice_are_rolled(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm)
    next_turn(gm)
    actions_done: list[int] = []
    save_service.on_save_crash = lambda: actions_done.append(len(gm.executed))

    vm.roll_dice()

    assert actions_done == [0]
    assert len(gm.executed) == 1


def test_the_crash_copy_is_the_game_before_the_dice(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)

    GameViewModel(gm)

    assert save_service.crash_copies == []


def test_coming_back_to_the_same_turn_does_not_write_the_copy_again(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    GameViewModel(gm)
    written = save_service.crash_copies[0].saved_at

    GameViewModel(gm)  # back from the pause menu

    assert save_service.crash_copies[0].saved_at == written


def test_save_and_exit_keeps_the_save_only(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm)

    assert vm.save_game() is True

    assert save_service.crash_copies == []
    assert gm.save_id is not None
    assert list(save_service.saves) == [gm.save_id]


def test_a_game_loaded_from_its_crash_copy_replaces_its_save_once_saved(save_service: FakeSaveService) -> None:
    base = save_service.add("game_test", "turn 1")
    crash_id = save_service.save_crash(None, base.id, "game_test", "turn 4")
    gm = build_game_manager()
    gm.save_id, gm.crash_id = base.id, crash_id
    vm = GameViewModel(gm)
    # The turns go on in the same crash copy.
    assert [save.id for save in save_service.crash_copies] == [crash_id]

    vm.save_game()

    assert list(save_service.saves) == [base.id]
    assert save_service.saves[base.id][1] == gm.serialise()


def test_a_failed_save_keeps_the_crash_copy(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm)
    save_service.fail = True

    assert vm.save_game() is False

    assert len(save_service.crash_copies) == 1


def test_exit_without_saving_deletes_the_crash_copy_and_keeps_the_save(save_service: FakeSaveService) -> None:
    base = save_service.add("game_test", "turn 1")
    gm = build_game_manager()
    gm.save_id = base.id
    vm = GameViewModel(gm)

    vm.quit_game()

    assert list(save_service.saves) == [base.id]
    assert save_service.saves[base.id][1] == "turn 1"
    assert gm.left


def test_a_game_cut_by_the_partner_keeps_its_crash_copy(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm, navigation_manager=Mock())
    gm.ended = True

    assert vm.leave_if_ended() is True

    assert crash_copies(save_service) == [gm.serialise()]
    assert gm.left
    next_turn(gm)
    vm.end_turn_monster()
    assert '"turn": 0' in crash_copies(save_service)[0]


@pytest.mark.parametrize("end", ["open_victory", "open_game_over"])
def test_the_end_of_the_game_deletes_the_crash_copy(save_service: FakeSaveService, end: str) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm, navigation_manager=Mock())

    getattr(vm, end)()

    assert save_service.crash_copies == []


def test_the_crash_copy_is_written_in_the_background(save_service: FakeSaveService) -> None:
    jobs: list[Callable[[], None]] = []
    gm = build_game_manager()
    gm.auto_save = AutoSave(gm, save_service, run_in_background=jobs.append)

    GameViewModel(gm)

    assert save_service.crash_copies == []
    jobs[0]()
    assert len(save_service.crash_copies) == 1


def test_a_copy_written_after_exit_is_not_kept(save_service: FakeSaveService) -> None:
    jobs: list[Callable[[], None]] = []
    gm = build_game_manager()
    gm.auto_save = AutoSave(gm, save_service, run_in_background=jobs.append)
    vm = GameViewModel(gm)

    vm.quit_game()
    jobs[0]()

    assert save_service.crash_copies == []


def build_player_2_game_manager() -> FakeGameManagerService:
    """A multiplayer game seen by player 2."""
    current_map = build_sample_map()
    current_map.players.append(PlayerFactory.create_default("PlayerBase"))
    gm = build_game_manager(current_map)
    gm.index = 1
    return gm


def test_player_2_has_no_settings_and_does_not_save_a_multiplayer_game(save_service: FakeSaveService) -> None:
    gm = build_player_2_game_manager()
    vm = GameViewModel(gm)

    assert vm.shows_settings is False
    assert vm.can_save is False
    assert vm.save_game() is False
    assert save_service.saves == {}
    assert gm.serialise_calls == 0


def test_player_2_keeps_no_crash_copy(save_service: FakeSaveService) -> None:
    gm = build_player_2_game_manager()

    GameViewModel(gm)

    assert gm.auto_save is None
    assert save_service.saves == {}


def test_player_2_can_not_open_the_pause_menu() -> None:
    vm = GameViewModel(build_player_2_game_manager(), navigation_manager=Mock())

    vm.open_pause_menu()

    assert vm.pause_menu.value is None


def test_the_pause_menu_opens_over_the_game_and_resume_closes_it() -> None:
    navigation = Mock()
    vm = GameViewModel(build_game_manager(), navigation_manager=navigation)

    vm.pause()
    menu = vm.pause_menu.value
    assert menu is not None
    menu.resume()

    assert vm.pause_menu.value is None
    navigation.goto.assert_not_called()


def test_the_bots_wait_while_the_pause_menu_is_open(monkeypatch: pytest.MonkeyPatch) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm, navigation_manager=Mock())
    played = Mock()
    monkeypatch.setattr(gm, "play_partner_bot", played)

    vm.pause()
    vm.on_bot_step()
    played.assert_not_called()

    vm.pause_menu.value = None
    vm.on_bot_step()
    played.assert_called_once_with()


def test_player_1_has_the_settings() -> None:
    assert GameViewModel(build_game_manager()).shows_settings is True


def test_a_game_left_by_the_other_player_goes_back_to_the_main_menu() -> None:
    from ocd_app.views.HomeView import HomeView

    gm = build_game_manager()
    navigation = Mock()
    vm = GameViewModel(gm, navigation_manager=navigation)
    assert vm.leave_if_ended() is False

    gm.ended = True

    assert vm.leave_if_ended() is True
    assert gm.left is True
    navigation.goto.assert_called_once_with(HomeView)


# --- sounds ---------------------------------------------------------------------


def build_with_audio(state_type: type) -> tuple[FakeGameManagerService, GameViewModel, Mock]:
    gm = build_game_manager()
    gm.set_state(state_type)
    audio = Mock()
    return gm, GameViewModel(gm, audio), audio


def test_a_move_plays_the_move_sound() -> None:
    _, vm, audio = build_with_audio(StatePlayer)

    vm.move_player(1, 0)

    audio.play.assert_called_once_with(SoundEffect.MOVE)


def test_a_refused_move_plays_nothing() -> None:
    _, vm, audio = build_with_audio(StatePlayer)

    vm.move_player(1, 1)  # wall

    audio.play.assert_not_called()


def test_an_attack_plays_the_attack_sound() -> None:
    gm, vm, audio = build_with_audio(StatePlayer)
    player = gm.map.players[0]
    player.posx, player.posy, player.attack_total = 2, 1, 4

    vm.attack_monster(0)

    audio.play.assert_called_once_with(SoundEffect.ATTACK)


def test_a_dice_roll_plays_the_dice_sound() -> None:
    gm, vm, audio = build_with_audio(StateRollDice)
    gm.on_next = lambda: gm.set_state(StateAssignDice)

    vm.roll_dice()

    audio.play.assert_called_once_with(SoundEffect.DICE)


def end_turn_with_real_monster_attack(defense: int, next_to_monster: bool = True) -> Mock:
    """End the player's turn: entering the real StateMonster moves the monster and applies its attack."""
    gm, vm, audio = build_with_audio(StatePlayer)
    player = gm.map.players[0]
    player.defense_total = defense
    gm.map.monsters[0].range = 2  # one orthogonal step
    if next_to_monster:
        player.posx, player.posy = 2, 1
    gm.on_next = lambda: gm.set_state(StateMonster)

    vm.end_turn()

    return audio


def test_a_monster_hit_plays_the_attack_sound() -> None:
    audio = end_turn_with_real_monster_attack(defense=1)  # 2 attack // 1 defense = 2 damage

    audio.play.assert_called_once_with(SoundEffect.ATTACK)


def test_a_monster_attack_without_damage_plays_the_block_sound() -> None:
    audio = end_turn_with_real_monster_attack(defense=5)  # 2 attack // 5 defense = 0 damage

    audio.play.assert_called_once_with(SoundEffect.BLOCK)


def test_a_monster_out_of_range_plays_nothing() -> None:
    audio = end_turn_with_real_monster_attack(defense=1, next_to_monster=False)

    audio.play.assert_not_called()


def test_the_end_of_the_monster_turn_plays_nothing() -> None:
    gm, vm, audio = build_with_audio(StatePlayer)
    player = gm.map.players[0]
    player.posx, player.posy = 2, 1
    gm.set_state(StateMonster)
    gm.on_next = lambda: gm.set_state(StateRollDice)

    vm.end_turn_monster()

    audio.play.assert_not_called()


# --- end of level reward ----------------------------------------------------------


@pytest.mark.parametrize(
    ("stats", "stat_name"),
    [((1, 0, 0, 0), "move"), ((0, 1, 0, 0), "attack"), ((0, 0, 1, 0), "defense"), ((0, 0, 0, 1), "range")],
)
def test_a_stat_reward_upgrades_the_chosen_stat(stats, stat_name) -> None:
    gm = build_game_manager()
    player = gm.map.players[0]
    before = {name: getattr(player, name) for name in ("move", "attack", "defense", "range")}

    GameViewModel(gm).upgrade_player_stat(stats)

    after = {name: getattr(player, name) for name in before}
    assert after == {name: before[name] + (name == stat_name) for name in before}


def test_the_game_is_won_in_state_win() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)
    assert not vm.is_won

    gm.set_state(StateWin)

    assert vm.is_won


def test_open_victory_shows_the_won_end_of_game(monkeypatch: pytest.MonkeyPatch) -> None:
    gm = build_game_manager()
    gm.set_state(StateWin)
    navigation = Mock()
    vm = GameViewModel(gm, Mock(), navigation_manager=navigation)
    end_game_view = Mock()
    monkeypatch.setattr(end_game_module, "EndGameView", end_game_view)

    vm.open_victory()
    open_end = navigation.goto.call_args.args[0]
    open_end("screen", "manager")

    end_game_view.assert_called_once_with(
        "screen", "manager", won=True, level=vm.level, game_manager=gm
    )


# --- help zones -------------------------------------------------------------------


def test_the_move_zone_is_empty_before_the_dice_are_assigned() -> None:
    gm = build_game_manager()
    gm.set_state(StateAssignDice)

    assert GameViewModel(gm).move_zone == frozenset()


def test_the_move_zone_holds_the_tiles_reachable_with_the_move_points() -> None:
    gm = build_game_manager()  # player at (0, 0) with 4 move points, wall at (1, 1)
    gm.set_state(StatePlayer)

    assert GameViewModel(gm).move_zone == {(1, 0), (0, 1), (2, 0), (0, 2)}


def test_the_move_zone_shrinks_after_a_move() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)

    vm.move_player(1, 0)  # 2 of the 4 move points

    assert vm.move_zone == {(0, 0), (2, 0)}



def build_attack_scene(state_type: type = StatePlayer) -> tuple[FakeGameManagerService, GameViewModel]:
    """The player at (1, 2), next to the monster at (2, 2), with enough attack to hit it."""
    gm = build_game_manager()
    gm.set_state(state_type)
    player = gm.map.players[0]
    player.posx, player.posy, player.attack_total = 1, 2, 3
    return gm, GameViewModel(gm)


def test_both_zones_are_shown_from_the_start_of_the_turn() -> None:
    _, vm = build_attack_scene()

    assert not vm.zones_hidden
    assert vm.attack_zone == {(2, 2)}
    assert vm.move_zone != frozenset()


def test_a_click_on_the_player_hides_both_zones() -> None:
    _, vm = build_attack_scene()

    assert vm.on_grid_click(1, 2)

    assert vm.zones_hidden
    assert vm.attack_zone == frozenset()
    assert vm.move_zone == frozenset()


def test_a_second_click_on_the_player_shows_the_zones_again() -> None:
    _, vm = build_attack_scene()
    vm.on_grid_click(1, 2)

    vm.on_grid_click(1, 2)

    assert not vm.zones_hidden
    assert vm.attack_zone == {(2, 2)}


def test_only_the_monsters_in_range_are_in_the_attack_zone() -> None:
    gm, vm = build_attack_scene()
    gm.map.players[0].posx, gm.map.players[0].posy = 0, 0  # far from the monster

    assert vm.attack_zone == frozenset()


def test_a_click_on_a_monster_in_the_attack_zone_attacks_it() -> None:
    gm, vm = build_attack_scene()

    assert vm.on_grid_click(2, 2)

    assert gm.map.monsters[0].hp == 4


def test_a_click_on_a_monster_out_of_range_does_not_attack() -> None:
    gm, vm = build_attack_scene()
    gm.map.players[0].posx, gm.map.players[0].posy = 0, 0

    assert not vm.on_grid_click(2, 2)

    assert gm.map.monsters[0].hp == 5


def test_the_zones_are_empty_before_the_dice_are_assigned() -> None:
    _, vm = build_attack_scene(StateAssignDice)

    assert not vm.on_grid_click(1, 2)

    assert not vm.zones_hidden
    assert vm.attack_zone == frozenset()


def test_a_monster_in_range_is_not_in_the_attack_zone_without_enough_attack() -> None:
    gm, vm = build_attack_scene()
    gm.map.monsters[0].defense = 4  # the player has 3 attack points

    assert vm.attack_zone == frozenset()

    assert not vm.on_grid_click(2, 2)
    assert gm.map.monsters[0].hp == 5


# --- skills -------------------------------------------------------------------


def build_skill_scene(character: str, hp: int = 6) -> tuple[FakeGameManagerService, GameViewModel, Mock]:
    """A player of the given character, with the dice (1, 2, 3) rolled and to assign."""
    current_map = build_sample_map()
    player = PlayerFactory.create_default(character)
    player.hp = hp
    player.dices = (1, 2, 3)
    current_map.players[0] = player
    gm = build_game_manager(current_map)
    gm.set_state(StateAssignDice)
    audio = Mock()
    return gm, GameViewModel(gm, audio), audio


def test_the_player_view_model_matches_the_character() -> None:
    _, vm, _ = build_skill_scene("Witch")

    assert type(vm.player_view_model) is RerollPlayerViewModel


def test_use_skill_rolls_the_dice_again_with_the_dice_sound(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_lib.actions.player_actions.WitchAction.randint", lambda a, b: 6)
    _, vm, audio = build_skill_scene("Witch")
    assert vm.can_use_skill

    assert vm.use_skill()

    assert vm.player_dice == (6, 6, 6)
    audio.play.assert_called_once_with(SoundEffect.DICE)
    assert not vm.can_use_skill


def test_the_skill_is_only_used_before_the_dice_are_assigned() -> None:
    gm, vm, audio = build_skill_scene("Witch")
    gm.set_state(StatePlayer)

    assert not vm.can_use_skill
    assert not vm.use_skill()
    audio.play.assert_not_called()


def test_assign_dice_executes_the_actions_of_the_assignment() -> None:
    gm, vm, _ = build_skill_scene("Ranger")
    gm.on_next = lambda: gm.set_state(StatePlayer)
    assignment = vm.new_dice_assignment()
    assignment.assign(0, DiceSlot.RANGE)
    assignment.assign(1, DiceSlot.ATTACK)
    assignment.assign(2, DiceSlot.DEFENSE)

    assert vm.assign_dice(assignment)

    assert [type(action) for action in gm.executed] == [RangerAction, AssignDiceAction]
    player = gm.map.players[0]
    assert vm.player_stats.range == player.range + 1  # the range card shows the range of the turn


def test_assign_dice_refuses_an_incomplete_assignment() -> None:
    gm, vm, _ = build_skill_scene("PlayerBase")

    assert not vm.assign_dice(vm.new_dice_assignment())
    assert gm.executed == []


def test_roll_dice_in_state_monster_advances_and_rolls() -> None:
    gm, vm, audio = build_with_audio(StateMonster)
    # in StateMonster, next transitions to StateRollDice, then rolling advances to StateAssignDice
    def handle_next() -> None:
        if isinstance(gm.state(), StateMonster):
            gm.set_state(StateRollDice)
        elif isinstance(gm.state(), StateRollDice):
            gm.set_state(StateAssignDice)

    gm.on_next = handle_next

    assert vm.can_roll_dice
    assert vm.roll_dice()
    assert vm.is_state_active(StateAssignDice)
    assert vm.turn_number == 2
    audio.play.assert_called_once_with(SoundEffect.DICE)


def test_button_states_and_phases() -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm)

    gm.set_state(StateRollDice)
    assert vm.can_roll_dice
    assert not vm.is_assign_dice_phase
    assert not vm.can_end_turn

    gm.set_state(StateMonster)
    assert vm.can_roll_dice
    assert not vm.is_assign_dice_phase
    assert not vm.can_end_turn

    gm.set_state(StateAssignDice)
    assert not vm.can_roll_dice
    assert vm.is_assign_dice_phase
    assert not vm.can_end_turn

    gm.set_state(StatePlayer)
    assert not vm.can_roll_dice
    assert not vm.is_assign_dice_phase
    assert vm.can_end_turn


def test_sync_network_state() -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm)

    assert vm.sync_network_state() == (False, False)

    # Simulate dirty state from server via consume_dirty method
    dirty_flag = [True]
    gm.consume_dirty = lambda: dirty_flag.pop(0) if dirty_flag else False
    assert vm.sync_network_state() == (True, False)
    assert vm.sync_network_state() == (False, False)


def test_can_rollback_last_action_uses_the_local_player_and_one_action() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    gm.can_reverse_result = True
    vm = GameViewModel(gm)
    gm.can_reverse_calls.clear()  # already asked once, to show the undo button

    assert vm.can_rollback_last_action()
    assert gm.can_reverse_calls == [(gm.player_index, 1)]

    gm.can_reverse_result = False
    assert not vm.can_rollback_last_action()


def test_rollback_last_action_reverses_one_action() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)

    assert vm.rollback_last_action()
    assert gm.reverse_calls == 1


def test_rollback_last_action_returns_false_when_the_manager_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    vm = GameViewModel(gm)
    reverse = Mock(side_effect=ArgumentError("not reversible"))
    monkeypatch.setattr(gm, "reverse", reverse)

    assert not vm.rollback_last_action()
    reverse.assert_called_once_with(1)


def test_open_game_over() -> None:
    navigation = Mock()
    vm = GameViewModel(build_game_manager(), Mock(), navigation_manager=navigation)

    vm.open_game_over()

    assert navigation.goto.call_count == 1


def test_the_reward_closes_its_popup_and_the_game_goes_on() -> None:
    gm = build_game_manager()
    gm.set_state(StateEndLvl)
    gm.on_next = lambda: gm.set_state(StateRollDice)
    vm = GameViewModel(gm, Mock(), navigation_manager=Mock())

    vm.open_end_level()
    rewards = vm.end_level.value
    assert rewards is not None
    rewards.choose_stat(0)

    assert vm.end_level.value is None
    assert gm.next_calls == 1
    assert vm.controls.value.can_roll_dice



# --- multiplayer: a dead player watches, the rewards of the end of level ---------------------


def build_multiplayer_game_manager(state_type: type[AbcState] = StateRollDice) -> FakeGameManagerService:
    gm = build_player_2_game_manager()
    gm.multiplayer = True
    gm.set_state(state_type)
    return gm


def test_a_dead_player_watches_the_other_one_instead_of_losing() -> None:
    gm = build_multiplayer_game_manager(StateMonster)
    vm = GameViewModel(gm)
    vm.player.hp = 0

    assert vm.is_spectating is True
    assert vm.is_game_over is False
    assert vm.can_roll_dice is False
    assert vm.waiting_button_state == (True, WaitingButtonStatus.SPECTATING)

    gm.set_state(StateRollDice)
    assert vm.can_roll_dice is False


def test_the_game_is_lost_once_every_player_is_dead() -> None:
    gm = build_multiplayer_game_manager(StateGameOver)
    vm = GameViewModel(gm)

    assert vm.is_game_over is True


def test_a_solo_player_dead_after_the_monsters_has_lost() -> None:
    gm = build_game_manager()
    gm.set_state(StateMonster)
    vm = GameViewModel(gm)
    vm.player.hp = 0

    assert vm.is_spectating is False
    assert vm.is_game_over is True


def test_a_game_left_while_the_reward_is_chosen_goes_back_to_the_main_menu() -> None:
    from ocd_app.views.HomeView import HomeView

    gm = build_game_manager()
    gm.set_state(StateEndLvl)
    navigation = Mock()
    vm = GameViewModel(gm, Mock(), navigation_manager=navigation)
    vm.open_end_level()
    rewards = vm.end_level.value
    assert rewards is not None

    gm.ended = True  # the other player left meanwhile
    rewards.choose_stat(0)

    assert gm.left
    navigation.goto.assert_called_once_with(HomeView)


def test_the_pause_menu_closes_when_the_end_of_the_level_opens(monkeypatch: pytest.MonkeyPatch) -> None:
    gm = build_game_manager()
    gm.multiplayer = True
    gm.set_state(StateRollDice)
    vm = GameViewModel(gm, Mock(), navigation_manager=Mock())
    vm.pause()
    assert vm.pause_menu.value is not None

    gm.set_state(StateEndLvl)  # a state of the game server, received under the menu
    monkeypatch.setattr(gm, "consume_dirty", lambda: True)
    vm.on_network_update()

    assert vm.pause_menu.value is None
    assert vm.end_level.value is not None


def test_the_reward_popup_is_not_opened_again_once_the_reward_is_chosen() -> None:
    gm = build_multiplayer_game_manager(StateEndLvl)
    vm = GameViewModel(gm)
    assert vm.should_open_end_level is True

    vm.heal_player()

    assert vm.should_open_end_level is False
    assert vm.waiting_button_state == (
        True,
        WaitingButtonStatus.WAITING_FOR_PARTNER,
    )


def test_after_the_monsters_one_click_rolls_the_dice_in_multiplayer() -> None:
    gm = build_multiplayer_game_manager(StateMonster)
    vm = GameViewModel(gm)

    vm.roll_dice()

    assert gm.next_calls == 1
    assert [type(action) for action in gm.executed] == [RollDiceAction]


def test_the_game_waits_while_the_connection_comes_back() -> None:
    gm = build_multiplayer_game_manager(StateRollDice)
    gm.index = 0
    vm = GameViewModel(gm)
    assert vm.can_roll_dice is True

    gm.reconnecting = True

    assert vm.waiting_button_state == (True, WaitingButtonStatus.RECONNECTING)
    assert vm.can_roll_dice is False
    gm.set_state(StatePlayer)
    assert vm.can_end_turn is False


def test_the_partner_is_named_by_the_game_server_and_not_by_the_lobby_party() -> None:
    gm = build_multiplayer_game_manager(StateRollDice)
    gm.pseudos = ["Mind", "Dorian"]
    vm = GameViewModel(gm)  # player 2: Dorian

    # The lobby party may be a solo one again (lobby connection cut): it is not used.
    assert vm.partner_name == "Mind"
    gm.index = 0
    vm.player_index = 0
    assert vm.partner_name == "Dorian"


def test_the_partner_is_named_by_their_class_before_the_server_sends_the_pseudos() -> None:
    gm = build_multiplayer_game_manager(StateRollDice)
    vm = GameViewModel(gm)

    assert vm.partner is not None
    assert vm.partner_name == str(getattr(vm.partner, "name", type(vm.partner).__name__))


def test_the_panel_of_the_player_shows_their_pseudo_sent_by_the_game_server() -> None:
    gm = build_multiplayer_game_manager(StateRollDice)
    gm.pseudos = ["Mind", "Dorian"]
    vm = GameViewModel(gm)  # player 2

    assert vm.player_name == "Dorian"


def test_the_panel_of_a_solo_player_shows_the_pseudo_of_the_account() -> None:
    vm = GameViewModel(build_game_manager())

    assert vm.player_name == "testplayer"


def bot_game(state_type: type[AbcState] = StateRollDice) -> FakeGameManagerService:
    gm = build_game_manager()
    gm.set_state(state_type)
    driver = Mock(spec=BotDriver)
    driver.paused = False
    driver.speed = BotSpeed.NORMAL
    gm.bot_driver = driver
    return gm


def test_a_game_played_by_the_bot_is_never_saved() -> None:
    gm = bot_game()
    vm = GameViewModel(gm, save_service=FakeSaveService())

    assert vm.is_bot_game is True
    assert vm.shows_settings is False
    assert vm.can_save is False
    assert gm.auto_save is None


def test_the_player_can_not_play_a_game_played_by_the_bot() -> None:
    vm = GameViewModel(bot_game(), save_service=FakeSaveService())

    assert vm.can_roll_dice is False


def test_the_player_can_not_move_nor_end_the_turn_of_the_bot() -> None:
    gm = bot_game(StatePlayer)
    vm = GameViewModel(gm, save_service=FakeSaveService())

    assert vm.can_end_turn is False
    assert vm.on_grid_click(1, 0) is False
    assert gm.executed == []


def test_the_dice_of_the_bot_are_put_in_their_slots() -> None:
    vm = GameViewModel(build_game_manager(), save_service=FakeSaveService())

    assignment = vm.dice_assignment_of(AssignDiceAction(0, 2, 0, 1))

    assert assignment.slots == {DiceSlot.MOVE: 2, DiceSlot.ATTACK: 0, DiceSlot.DEFENSE: 1}
    assert assignment.is_complete


def test_the_die_put_on_the_range_by_the_bot_ranger_goes_to_the_range_slot() -> None:
    _, vm, _ = build_skill_scene("Ranger")

    assignment = vm.dice_assignment_of(AssignDiceAction(0, None, 1, 2), RangerAction(0, 0))

    assert assignment.slots == {DiceSlot.RANGE: 0, DiceSlot.ATTACK: 1, DiceSlot.DEFENSE: 2}
    assert assignment.is_complete


def game_with_a_bot_partner(
    game_id: str = "game_bot_3f9a1c2e", character: str = "PlayerBase"
) -> LocalCoopGameManagerService:
    """A real game of the player (player 1) with a bot partner (player 2), at the dice roll."""
    tiles = [[Tile(True, char == "M", char == "P") for char in row] for row in ["P...", "P...", "...M"]]
    grid = Grid(tiles=tiles, monster=Monster(5, 2, 2, 1, 1, 0, 0, "Goblin"))
    players = [PlayerFactory.create_default(character), PlayerFactory.create_default("Ranger")]
    return LocalCoopGameManagerService(
        GameManager(Board([grid], players, 0)), game_id, BotPlayer(Genome.default(), player=1)
    )


def test_a_game_with_a_bot_partner_is_saved_like_a_solo_game(save_service: FakeSaveService) -> None:
    coop = game_with_a_bot_partner()
    vm = GameViewModel(coop)

    assert vm.save_game() is True

    assert coop.save_id is not None
    summary, data = save_service.saves[coop.save_id]
    assert summary.name == "game_bot_3f9a1c2e"
    assert data == coop.serialise()


@pytest.mark.parametrize("state_type", [StateRollDice, StateMonster])
def test_a_game_with_a_bot_partner_can_not_be_saved_while_the_player_is_dead(state_type) -> None:
    coop = game_with_a_bot_partner()
    coop.manager.state = state_type(coop.manager.board)
    coop.board().players[0].hp = 0

    assert GameViewModel(coop).can_save is False


def test_no_turn_indicator_while_the_bot_plays_the_game() -> None:
    coop = game_with_a_bot_partner()
    coop.bot_driver = BotDriver(BotPlayer(Genome.default()), coop.manager, turn=coop.turn)
    for player in (0, 1):
        coop.turn.execute(DefinedRollDiceAction(player, [(3, 4, 5)]))
    for player in (0, 1):
        coop.turn.execute(AssignDiceAction(player, 0, 1, 2))
    coop.turn.end_turn(0)  # au tour du bot partenaire

    assert GameViewModel(coop).waiting_button_state == (False, None)


def test_the_skill_is_gone_once_the_dice_are_given_while_the_partner_still_places_theirs() -> None:
    coop = game_with_a_bot_partner(character="Witch")
    vm = GameViewModel(coop, audio=Mock())
    vm.roll()
    assert vm.controls.value.skill_shown
    assert vm.can_use_skill

    assignment = vm.new_dice_assignment()
    for die, slot in enumerate((DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE)):
        assignment.assign(die, slot)
    assert vm.assign_dice(assignment)
    vm.refresh()

    assert vm.is_state_active(StateAssignDice)  # the partner has not assigned yet
    assert not vm.controls.value.skill_shown
    assert not vm.can_use_skill
    assert not vm.use_skill()
