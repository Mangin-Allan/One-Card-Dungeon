"""The pause menu, described by nodes: same behavior, partial redraws without any rect in the view."""

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator
from unittest.mock import MagicMock

import pygame
import pytest
from pygame import Surface

from ocd_app.managers.AssetManager import AssetManager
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
from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel
from ocd_app.views.PauseMenuView import PauseMenuView

SCREEN_SIZE: tuple[int, int] = (640, 480)
ASSETS_DIRECTORY = Path(__file__).resolve().parents[3] / "assets"


@pytest.fixture(autouse=True)
def translations(i18n_service: object) -> None:
    """Provide in-memory labels without loading translation assets."""


@pytest.fixture
def screen() -> Iterator[Surface]:
    pygame.init()
    AssetManager.instance(str(ASSETS_DIRECTORY))
    surface = pygame.display.set_mode(SCREEN_SIZE)
    yield surface
    pygame.quit()


def make_menu(screen: Surface, *, saved: bool = False) -> tuple[PauseMenuView, MagicMock]:
    navigation = MagicMock(spec=NavigationManager)
    navigation.theme = Theme()
    view_model = PauseMenuViewModel(navigation, lambda: saved, MagicMock())
    view = PauseMenuView(screen, navigation, view_model)
    navigation.current_view = view
    return view, navigation


def test_the_menu_pushes_only_what_changes(screen: Surface) -> None:
    view, _ = make_menu(screen)
    resume, save, _ = (button.rect.center for button in view.buttons)

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(resume),
            motion((resume[0] + 1, resume[1])),  # same button: nothing to redraw
            motion(save),
            click(save),  # the save fails: the message appears
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)
    assert view.view_model.message.value.value == "save_failed"


def test_escape_resumes_the_game(screen: Surface) -> None:
    view, navigation = make_menu(screen)

    view.handle_event(key(pygame.K_ESCAPE))

    navigation.goto.assert_called_once_with(view.view_model.resume_view)


def test_a_replaced_menu_neither_draws_nor_keeps_its_bindings(screen: Surface) -> None:
    view, _ = make_menu(screen)
    message = view.view_model.message
    assert message.subscriber_count == 1

    view.dispose()
    with UpdateSpy(screen) as spy:
        view.handle_event(motion(view.buttons[0].rect.center))

    assert spy.rects == []
    assert message.subscriber_count == 0


def test_a_resized_menu_keeps_the_game_behind_it(screen: Surface) -> None:
    screen.fill((200, 120, 40))  # the game, before the popup opens
    view, _ = make_menu(screen)
    behind_at_open = view.backdrop.get_at((5, 5))

    wider = Surface((800, 480))
    wider.blit(screen, (80, 0))  # the display keeps the old picture (popup and veil) in the middle
    assert view.resize(wider)

    # The game is darkened once, as at the opening, not a second time over the old veil.
    assert view.backdrop.get_size() == (800, 480)
    assert view.backdrop.get_at((5, 5)) == behind_at_open
    assert view.backdrop.get_at((795, 5)) == behind_at_open
    # The popup is centered on the new screen.
    assert view.root.children[0].children[1].children[0].rect.center == (400, 240)
