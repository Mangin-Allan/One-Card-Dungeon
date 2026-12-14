"""The end of game popup, described by nodes: buttons, waiting text and the updates of the game server."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator
from unittest.mock import MagicMock

import pygame
import pytest
from fakes.PopupScreen import PopupScreen
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.RedrawCheck import (
    UpdateSpy,
    click,
    is_full_screen,
    key,
    motion,
    play,
)
from ocd_app.services.Themes import Theme
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.views.game.EndGamePopupView import EndGamePopupView
from ocd_app.views.HomeView import HomeView
from ocd_app.views.NewGameView import NewGameView
from ocd_lib.state.StateGameOver import StateGameOver
from pygame import Surface

SCREEN_SIZE: tuple[int, int] = (640, 480)


@pytest.fixture(autouse=True)
def translations(i18n_service: object) -> None:
    """Provide in-memory labels without loading translation assets."""


@pytest.fixture
def screen() -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode(SCREEN_SIZE)
    yield surface
    pygame.quit()


def multiplayer_game(player_index: int) -> MagicMock:
    game_manager = MagicMock()
    game_manager.is_multiplayer = True
    game_manager.has_partner_bot = False
    game_manager.player_index = player_index
    game_manager.has_ended = False
    game_manager.state.return_value = StateGameOver.__new__(StateGameOver)
    return game_manager


def make_popup(
    screen: Surface, *, won: bool = True, game_manager: MagicMock | None = None
) -> tuple[PopupScreen, EndGamePopupView, MagicMock]:
    navigation = MagicMock(spec=NavigationManager)
    navigation.theme = Theme()
    popup = EndGamePopupView(navigation.theme, EndGameViewModel(won, 1, navigation, game_manager))
    view = PopupScreen(screen, navigation, popup)
    navigation.current_view = view
    return view, popup, navigation


def test_the_popup_pushes_only_the_hovered_buttons(screen: Surface) -> None:
    view, popup, _ = make_popup(screen)
    first, second = popup.buttons[0].rect.center, popup.buttons[1].rect.center

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(first),
            motion((first[0] + 1, first[1])),  # same button: nothing to redraw
            motion(second),
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_the_buttons_and_the_keys_play_again_or_go_to_the_menu(screen: Surface) -> None:
    view, popup, navigation = make_popup(screen, won=False)

    view.handle_event(key(pygame.K_RETURN))
    navigation.goto.assert_called_once_with(NewGameView)

    navigation.goto.reset_mock()
    view.handle_event(key(pygame.K_ESCAPE))
    navigation.goto.assert_called_once_with(HomeView)

    navigation.goto.reset_mock()
    view.handle_event(click(popup.buttons[1].rect.center))
    navigation.goto.assert_called_once_with(HomeView)


def test_player_2_waits_without_buttons(screen: Surface) -> None:
    view, popup, navigation = make_popup(screen, game_manager=multiplayer_game(1))
    button = popup.buttons[0]

    assert button.parent is not None and not button.parent.visible
    view.handle_event(click(button.rect.center))
    view.handle_event(key(pygame.K_RETURN))
    navigation.goto.assert_not_called()


def test_player_2_leaves_the_party_with_the_icon(screen: Surface, monkeypatch: pytest.MonkeyPatch) -> None:
    party_service = MagicMock()
    monkeypatch.setattr(
        "ocd_app.shared.IPartyService.IPartyService.instance",
        classmethod(lambda _cls: party_service),
    )
    game_manager = multiplayer_game(1)
    view, popup, navigation = make_popup(screen, game_manager=game_manager)
    button = popup.leave_button

    assert button.visible
    assert button.rect.topright == (popup.content.rect.right - 16, popup.content.rect.top + 16)
    view.handle_event(click(button.rect.center))

    party_service.leave_party.assert_called_once_with()
    game_manager.leave.assert_called_once_with()
    navigation.goto.assert_called_once_with(HomeView)


def test_only_a_player_who_waits_has_the_leave_icon(screen: Surface) -> None:
    for game_manager in (None, multiplayer_game(0)):
        _, popup, _ = make_popup(screen, game_manager=game_manager)
        assert not popup.leave_button.visible


def test_player_2_follows_player_1_back_to_the_menu(screen: Surface) -> None:
    game_manager = multiplayer_game(1)
    _, _, navigation = make_popup(screen, game_manager=game_manager)
    on_state_updated = game_manager.set_on_state_updated.call_args.args[0]

    game_manager.has_ended = True
    on_state_updated()  # the thread of the connection: nothing happens before the next frame
    navigation.goto.assert_not_called()
    MainThreadExecutor.run_pending()

    game_manager.leave.assert_called_once_with()
    navigation.goto.assert_called_once_with(HomeView)


def test_a_closed_popup_ignores_the_updates(screen: Surface) -> None:
    game_manager = multiplayer_game(1)
    view, popup, navigation = make_popup(screen, game_manager=game_manager)
    on_state_updated = game_manager.set_on_state_updated.call_args.args[0]

    view.dispose()
    game_manager.has_ended = True
    on_state_updated()
    MainThreadExecutor.run_pending()

    navigation.goto.assert_not_called()
    assert popup.view_model.tasks.cancelled
