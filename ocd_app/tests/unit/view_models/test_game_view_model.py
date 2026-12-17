import pytest
from fakes.GameScenes import (
    build_game_manager,
    build_multiplayer_game_manager,
    build_skill_scene,
    build_with_audio,
)
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_app.view_models.RerollPlayerViewModel import RerollPlayerViewModel
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateRollDice import StateRollDice


def test_the_parts_of_the_screen_share_the_same_game() -> None:
    gm = build_game_manager()

    vm = GameViewModel(gm)

    context = vm.context
    assert context.game_manager is gm
    parts = (vm.info, vm.phase, vm.session, vm.turn, vm.popups, vm.screen, vm.commands, vm.bot)
    assert all(part.context is context for part in parts)
    assert vm.turn.player_view_model is vm.player_view_model is vm.phase.player_view_model


def test_a_game_without_a_current_map_has_no_screen() -> None:
    gm = build_game_manager()
    gm.remove_current_map()

    with pytest.raises(ValueError, match="requires a current map"):
        GameViewModel(gm)


def test_the_player_view_model_matches_the_character() -> None:
    _, vm, _ = build_skill_scene("Witch")

    assert type(vm.player_view_model) is RerollPlayerViewModel


def test_turn_number_is_preserved_when_the_game_view_model_is_recreated() -> None:
    gm, vm, _ = build_with_audio(StateMonster)
    gm.on_next = lambda: gm.set_state(StateRollDice)

    vm.turn.roll_dice()

    assert vm.info.turn_number == 2
    assert GameViewModel(gm).info.turn_number == 2


def test_a_state_of_the_server_is_shown_at_the_next_frame() -> None:
    gm = build_multiplayer_game_manager()
    gm.synced = False
    vm = GameViewModel(gm)
    assert gm.on_state_updated is not None

    gm.on_state_updated()  # on the thread of the connection
    assert vm.screen.syncing.value
    MainThreadExecutor.run_pending()

    assert not vm.screen.syncing.value


def test_a_state_received_after_the_screen_is_gone_is_not_shown() -> None:
    gm = build_multiplayer_game_manager()
    gm.synced = False
    vm = GameViewModel(gm)
    assert gm.on_state_updated is not None

    vm.tasks.cancel()  # the screen goes away
    gm.on_state_updated()
    MainThreadExecutor.run_pending()

    assert vm.screen.syncing.value
