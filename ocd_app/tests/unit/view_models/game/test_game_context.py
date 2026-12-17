import pytest
from fakes.GameScenes import (
    build_game_manager,
    build_multiplayer_game_manager,
    build_sample_map,
)
from ocd_app.view_models.game.GameContext import GameContext
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


def test_the_context_reads_the_current_level_and_the_player_of_the_screen() -> None:
    gm = build_game_manager()

    context = GameContext(gm)

    assert context.level == 0
    assert context.current_map is gm.map
    assert context.monster is gm.map.monsters[0]
    assert context.player is gm.map.players[0]


def test_the_context_raises_on_a_game_without_a_current_map() -> None:
    gm = build_game_manager()
    gm.remove_current_map()

    with pytest.raises(ValueError, match="requires a current map"):
        GameContext(gm)


def test_is_state_active() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    context = GameContext(gm)

    assert context.is_state_active(StatePlayer)
    assert not context.is_state_active(StateRollDice)


def test_player_2_plays_the_second_player_of_the_map_with_the_first_as_partner() -> None:
    gm = build_multiplayer_game_manager()

    context = GameContext(gm)

    assert context.player_index == 1
    assert context.player is gm.map.players[1]
    assert context.partner is gm.map.players[0]


def test_a_solo_player_has_no_partner() -> None:
    assert GameContext(build_game_manager()).partner is None


def test_the_context_follows_the_game_to_its_next_level() -> None:
    gm = build_game_manager()
    context = GameContext(gm)
    assert context.follow_level() is False

    next_map = build_sample_map()
    gm.board().current_map = next_map
    gm.board().current_map_index = 1

    assert context.follow_level() is True
    assert (context.level, context.current_map) == (1, next_map)
    assert context.player is next_map.players[0]
    assert context.monster is next_map.monsters[0]
