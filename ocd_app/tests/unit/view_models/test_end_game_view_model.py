from unittest.mock import MagicMock

import pytest
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.views.HomeView import HomeView
from ocd_app.views.NewGameView import NewGameView
from ocd_lib.state.StateGameOver import StateGameOver


def test_victory_state() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=True, level=2)
    assert view_model.won
    assert view_model.level == 2


def test_victory_on_first_level_is_singular() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=True, level=0)
    assert view_model.won
    assert view_model.level == 0


def test_defeat_state() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=False, level=0)
    assert not view_model.won
    assert view_model.level == 0


# --- navigation ---------------------------------------------------------------


def test_main_menu_goes_to_the_home_screen() -> None:
    navigation = MagicMock()

    EndGameViewModel(won=False, level=0, navigation_manager=navigation).menu()

    navigation.goto.assert_called_once_with(HomeView)


def test_try_again_starts_a_new_game() -> None:
    navigation = MagicMock()

    EndGameViewModel(won=False, level=0, navigation_manager=navigation).replay()

    navigation.goto.assert_called_once_with(NewGameView)


def test_the_buttons_do_nothing_without_navigation() -> None:
    view_model = EndGameViewModel(won=False, level=0)

    view_model.replay()  # no error
    view_model.menu()


# --- multiplayer: player 1 chooses for both -----------------------------------------------------


def _multiplayer_game(player_index: int, state: object | None = None) -> MagicMock:
    game_manager = MagicMock()
    game_manager.is_multiplayer = True
    game_manager.has_partner_bot = False
    game_manager.player_index = player_index
    game_manager.has_ended = False
    game_manager.state.return_value = StateGameOver.__new__(StateGameOver) if state is None else state
    return game_manager


def test_player_1_returns_to_new_game_setup_for_both(monkeypatch: pytest.MonkeyPatch) -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(0)
    party_service = MagicMock()
    new_game_view = MagicMock()
    monkeypatch.setattr(
        "ocd_app.shared.IPartyService.IPartyService.instance",
        classmethod(lambda _cls: party_service),
    )
    monkeypatch.setattr("ocd_app.views.NewGameView.NewGameView", new_game_view)
    view_model = EndGameViewModel(won=False, level=3, navigation_manager=navigation, game_manager=game_manager)

    view_model.replay()

    game_manager.leave.assert_called_once_with()
    party_service.set_launch_mode.assert_called_once_with("newGame")
    navigation.goto.assert_called_once()
    screen, manager = object(), object()
    navigation.goto.call_args.args[0](screen, manager)
    new_game_view.assert_called_once_with(screen, manager, player_count=2)


def test_player_1_going_to_the_menu_leaves_the_game_for_both() -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(0)

    EndGameViewModel(won=True, level=3, navigation_manager=navigation, game_manager=game_manager).menu()

    game_manager.leave.assert_called_once_with()
    navigation.goto.assert_called_once_with(HomeView)


def test_player_2_waits_for_the_choice_of_player_1() -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(1)
    view_model = EndGameViewModel(won=False, level=0, navigation_manager=navigation, game_manager=game_manager)

    assert view_model.waits_for_player_one
    view_model.replay()
    view_model.menu()

    game_manager.restart.assert_not_called()
    game_manager.leave.assert_not_called()
    navigation.goto.assert_not_called()


def test_player_2_goes_back_to_the_menu_when_player_1_leaves(monkeypatch: pytest.MonkeyPatch) -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(1)
    party_service = MagicMock()
    party_service.party = {}
    monkeypatch.setattr(
        "ocd_app.shared.IPartyService.IPartyService.instance",
        classmethod(lambda _cls: party_service),
    )

    view_model = EndGameViewModel(won=False, level=0, navigation_manager=navigation, game_manager=game_manager)

    game_manager.has_ended = True
    view_model.on_network_update()

    navigation.goto.assert_called_once_with(HomeView)


def test_player_2_returns_to_new_game_when_the_party_enters_setup(monkeypatch: pytest.MonkeyPatch) -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(1)
    party_service = MagicMock()
    party_service.party = {"in_setup": True, "launch_mode": "newGame"}
    new_game_view = MagicMock()
    monkeypatch.setattr(
        "ocd_app.shared.IPartyService.IPartyService.instance",
        classmethod(lambda _cls: party_service),
    )
    monkeypatch.setattr("ocd_app.views.NewGameView.NewGameView", new_game_view)
    view_model = EndGameViewModel(won=False, level=0, navigation_manager=navigation, game_manager=game_manager)

    game_manager.has_ended = True
    game_manager.auto_save = MagicMock()
    view_model.on_network_update()

    navigation.goto.assert_called_once()
    screen, manager = object(), object()
    navigation.goto.call_args.args[0](screen, manager)
    new_game_view.assert_called_once_with(screen, manager, player_count=2)
    game_manager.leave.assert_called_once_with()
    assert game_manager.auto_save.stop.called


def test_a_game_with_a_bot_partner_is_played_again_like_a_solo_game(monkeypatch: pytest.MonkeyPatch) -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(0)
    game_manager.has_partner_bot = True
    party_service = MagicMock()
    monkeypatch.setattr(
        "ocd_app.shared.IPartyService.IPartyService.instance",
        classmethod(lambda _cls: party_service),
    )
    view_model = EndGameViewModel(won=False, level=0, navigation_manager=navigation, game_manager=game_manager)

    view_model.replay()

    navigation.goto.assert_called_once_with(NewGameView)
    party_service.set_launch_mode.assert_not_called()
    game_manager.set_on_state_updated.assert_not_called()
    game_manager.leave.assert_called_once_with()
