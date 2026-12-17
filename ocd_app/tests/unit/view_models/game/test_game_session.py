from collections.abc import Callable
from unittest.mock import Mock

from fakes.FakeGameManagerService import FakeGameManagerService
from fakes.FakeSaveService import FakeSaveService
from fakes.GameScenes import (
    bot_game,
    build_game_manager,
    build_player_2_game_manager,
    build_sample_map,
    game_with_a_bot_partner,
)
from ocd_app.services.AutoSave import AutoSave
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice

# --- saves --------------------------------------------------------------------


def test_save_game_creates_a_save_named_after_the_game(save_service: FakeSaveService) -> None:
    gm = FakeGameManagerService(build_sample_map(), game_id="game_3f9a1c2e")
    session = GameViewModel(gm).session

    assert session.save_game() is True

    assert gm.save_id is not None
    summary, data = save_service.saves[gm.save_id]
    assert summary.name == "game_3f9a1c2e"
    assert data == gm.serialise()


def test_saving_the_same_game_again_replaces_its_save(save_service: FakeSaveService) -> None:
    gm = FakeGameManagerService(build_sample_map())
    session = GameViewModel(gm).session

    session.save_game()
    first = gm.save_id
    session.save_game()

    assert gm.save_id == first
    assert list(save_service.saves) == [first]


def test_save_game_is_refused_once_the_dice_are_rolled(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)

    assert GameViewModel(gm).session.save_game() is False

    assert save_service.saves == {}
    assert gm.serialise_calls == 0


def test_a_failed_save_keeps_the_game_unsaved(save_service: FakeSaveService) -> None:
    save_service.fail = True
    gm = build_game_manager()

    assert GameViewModel(gm).session.save_game() is False

    assert gm.save_id is None


def test_player_2_does_not_save_a_multiplayer_game(save_service: FakeSaveService) -> None:
    gm = build_player_2_game_manager()

    assert GameViewModel(gm).session.save_game() is False

    assert save_service.saves == {}
    assert gm.serialise_calls == 0


def test_a_game_played_by_the_bot_is_never_saved() -> None:
    gm = bot_game()

    GameViewModel(gm, save_service=FakeSaveService())

    assert gm.auto_save is None


def test_a_game_with_a_bot_partner_is_saved_like_a_solo_game(save_service: FakeSaveService) -> None:
    coop = game_with_a_bot_partner()

    assert GameViewModel(coop).session.save_game() is True

    assert coop.save_id is not None
    summary, data = save_service.saves[coop.save_id]
    assert summary.name == "game_bot_3f9a1c2e"
    assert data == coop.serialise()


# --- autosave: the crash copy of the game -------------------------------------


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
    vm.turn.roll_dice()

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

    assert vm.turn.end_turn() is True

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

    vm.turn.roll_dice()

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

    assert GameViewModel(gm).session.save_game() is True

    assert save_service.crash_copies == []
    assert gm.save_id is not None
    assert list(save_service.saves) == [gm.save_id]


def test_a_game_loaded_from_its_crash_copy_replaces_its_save_once_saved(save_service: FakeSaveService) -> None:
    base = save_service.add("game_test", "turn 1")
    crash_id = save_service.save_crash(None, base.id, "game_test", "turn 4")
    gm = build_game_manager()
    gm.save_id, gm.crash_id = base.id, crash_id
    session = GameViewModel(gm).session
    # The turns go on in the same crash copy.
    assert [save.id for save in save_service.crash_copies] == [crash_id]

    session.save_game()

    assert list(save_service.saves) == [base.id]
    assert save_service.saves[base.id][1] == gm.serialise()


def test_a_failed_save_keeps_the_crash_copy(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    session = GameViewModel(gm).session
    save_service.fail = True

    assert session.save_game() is False

    assert len(save_service.crash_copies) == 1


def test_player_2_keeps_no_crash_copy(save_service: FakeSaveService) -> None:
    gm = build_player_2_game_manager()

    GameViewModel(gm)

    assert gm.auto_save is None
    assert save_service.saves == {}


def test_the_crash_copy_is_written_in_the_background(save_service: FakeSaveService) -> None:
    jobs: list[Callable[[], None]] = []
    gm = build_game_manager()
    gm.auto_save = AutoSave(gm, save_service, run_in_background=jobs.append)

    GameViewModel(gm)

    assert save_service.crash_copies == []
    jobs[0]()
    assert len(save_service.crash_copies) == 1


# --- leaving the game ---------------------------------------------------------


def test_exit_without_saving_deletes_the_crash_copy_and_keeps_the_save(save_service: FakeSaveService) -> None:
    base = save_service.add("game_test", "turn 1")
    gm = build_game_manager()
    gm.save_id = base.id

    GameViewModel(gm).session.quit_game()

    assert list(save_service.saves) == [base.id]
    assert save_service.saves[base.id][1] == "turn 1"
    assert gm.left


def test_a_copy_written_after_exit_is_not_kept(save_service: FakeSaveService) -> None:
    jobs: list[Callable[[], None]] = []
    gm = build_game_manager()
    gm.auto_save = AutoSave(gm, save_service, run_in_background=jobs.append)
    session = GameViewModel(gm).session

    session.quit_game()
    jobs[0]()

    assert save_service.crash_copies == []


def test_a_game_left_by_the_other_player_goes_back_to_the_main_menu() -> None:
    from ocd_app.views.HomeView import HomeView

    gm = build_game_manager()
    navigation = Mock()
    session = GameViewModel(gm, navigation_manager=navigation).session
    assert session.leave_if_ended() is False

    gm.ended = True

    assert session.leave_if_ended() is True
    assert gm.left is True
    navigation.goto.assert_called_once_with(HomeView)


def test_a_game_cut_by_the_partner_keeps_its_crash_copy(save_service: FakeSaveService) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm, navigation_manager=Mock())
    gm.ended = True

    assert vm.session.leave_if_ended() is True

    assert crash_copies(save_service) == [gm.serialise()]
    assert gm.left
    next_turn(gm)
    vm.turn.roll_dice()
    assert '"turn": 0' in crash_copies(save_service)[0]


# --- the game server ----------------------------------------------------------


def test_sync_network_state() -> None:
    gm = build_game_manager()
    session = GameViewModel(gm).session

    assert session.sync_network_state() == (False, False)

    # Simulate dirty state from server via consume_dirty method
    dirty_flag = [True]
    gm.consume_dirty = lambda: dirty_flag.pop(0) if dirty_flag else False
    assert session.sync_network_state() == (True, False)
    assert session.sync_network_state() == (False, False)
