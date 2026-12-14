"""The Load Game screen, described by nodes: the rows, the scroll and the deletion of a save."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator
from unittest.mock import MagicMock

import pygame
import pytest
from fakes.FakeSaveService import FakeSaveService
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
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.controls.PopupHost import PopupHost
from ocd_app.ui.load_game.SaveRow import SaveRow
from ocd_app.views.HomeView import HomeView
from ocd_app.views.load_game.DeleteSavePopupView import DeleteSavePopupView
from ocd_app.views.LoadGameView import LoadGameView
from pygame import Surface
from pygame.event import Event

SCREEN_SIZE: tuple[int, int] = (640, 480)


@pytest.fixture(autouse=True)
def translations(i18n_service: object) -> None:
    """Provide in-memory labels without loading translation assets."""


@pytest.fixture(autouse=True)
def api_answers_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """The requests run at once instead of in a thread; their answer waits for the game loop."""
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(lambda job: job()))


@pytest.fixture
def screen() -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode(SCREEN_SIZE)
    yield surface
    pygame.quit()


def make_screen(screen: Surface, save_service: FakeSaveService, saves: int) -> tuple[LoadGameView, MagicMock]:
    for index in range(saves):
        save_service.add(f"game_{index}")
    navigation = MagicMock(spec=NavigationManager)
    navigation.theme = Theme()
    view = LoadGameView(screen, navigation)
    navigation.current_view = view
    frame(view)  # the API answers with the saves
    return view, navigation


def frame(view: LoadGameView) -> None:
    """One frame of the game loop: the answers are applied, then pushed."""
    MainThreadExecutor.run_pending()
    view.update(16)


def wheel(position: tuple[int, int], y: int) -> Event:
    return Event(pygame.MOUSEWHEEL, x=0, y=y, pos=position)


def shown_rows(view: LoadGameView) -> list[SaveRow]:
    """The rows of the saves in view, from top to bottom."""
    return [row for row in view.save_list.items if isinstance(row, SaveRow) and row.visible]


def delete_popups(view: LoadGameView) -> list[DeleteSavePopupView]:
    """The confirmations of a deletion shown on the screen."""
    return [
        node.view for node in view.root.walk() if isinstance(node, PopupHost) and isinstance(node.view, DeleteSavePopupView)
    ]


def test_the_screen_pushes_only_what_changes(screen: Surface, save_service: FakeSaveService) -> None:
    view, _ = make_screen(screen, save_service, 6)
    first, second = (row.rect.center for row in shown_rows(view)[:2])
    cross = shown_rows(view)[0].delete_button.rect.center

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(first),
            motion((first[0] + 1, first[1])),  # same row: nothing to redraw
            motion(cross),  # the cross of the same row: the row stays highlighted
            motion(second),
            wheel(second, -1),  # the list scrolls
            key(pygame.K_UP),
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_the_wheel_and_the_arrows_scroll_within_the_list(screen: Surface, save_service: FakeSaveService) -> None:
    view, _ = make_screen(screen, save_service, 6)

    view.handle_event(wheel(shown_rows(view)[0].rect.center, -5))
    assert view.save_list.scroll == 2  # 6 saves, 4 rows
    titles = [save.title for save in view.view_model.saves.value]
    assert [row.line.title for row in shown_rows(view)] == titles[2:6]

    view.handle_event(key(pygame.K_UP))
    view.handle_event(key(pygame.K_PAGEUP))
    view.handle_event(key(pygame.K_UP))
    assert view.save_list.scroll == 0


def test_a_click_on_a_row_opens_its_save(screen: Surface, save_service: FakeSaveService) -> None:
    view, navigation = make_screen(screen, save_service, 2)
    second = shown_rows(view)[1]

    view.handle_event(click(second.rect.center))
    frame(view)

    # The fake saves have no game in them: the screen says it can't be read.
    assert view.view_model.message.value.value == "save_unreadable"
    navigation.goto.assert_not_called()


def test_the_screen_waits_while_the_game_server_opens_the_game(screen: Surface, save_service: FakeSaveService) -> None:
    view, navigation = make_screen(screen, save_service, 2)
    first = shown_rows(view)[0]
    view.view_model.launching.value = True

    view.handle_event(click(first.delete_button.rect.center))
    view.handle_event(key(pygame.K_ESCAPE))

    assert view.view_model.pending_delete.value is None
    navigation.goto.assert_not_called()


def test_the_empty_rows_and_the_message_without_saves(screen: Surface, save_service: FakeSaveService) -> None:
    view, _ = make_screen(screen, save_service, 0)

    assert not view.save_list.items
    assert view.view_model.no_save.value


def test_a_save_is_deleted_after_its_confirmation(screen: Surface, save_service: FakeSaveService) -> None:
    view, _ = make_screen(screen, save_service, 5)
    view.handle_event(wheel(shown_rows(view)[0].rect.center, -1))
    last = shown_rows(view)[3]
    deleted = view.view_model.saves.value[4]

    view.handle_event(click(last.delete_button.rect.center))
    (popup,) = delete_popups(view)
    assert popup.view_model.save == deleted
    view.handle_event(key(pygame.K_ESCAPE))  # Escape closes the popup, not the screen
    assert view.view_model.pending_delete.value is None
    assert not delete_popups(view)

    view.handle_event(click(last.delete_button.rect.center))
    (popup,) = delete_popups(view)
    view.handle_event(click(popup.delete_button.rect.center))
    frame(view)

    assert save_service.deleted == [deleted.id]
    assert len(view.save_list.items) == 4
    assert view.save_list.scroll == 0  # the list fits again
    titles = [save.title for save in view.view_model.saves.value]
    assert [row.line.title for row in shown_rows(view)] == titles[0:4]


def test_escape_goes_back_to_the_main_menu(screen: Surface, save_service: FakeSaveService) -> None:
    view, navigation = make_screen(screen, save_service, 1)

    view.handle_event(key(pygame.K_ESCAPE))

    navigation.goto.assert_called_once_with(HomeView)


def test_a_replaced_screen_keeps_no_binding(screen: Surface, save_service: FakeSaveService) -> None:
    view, _ = make_screen(screen, save_service, 2)
    saves, message = view.view_model.saves, view.view_model.message
    assert saves.subscriber_count > 0

    view.dispose()

    assert saves.subscriber_count == 0
    assert message.subscriber_count == 0
    assert view.view_model.tasks.cancelled
