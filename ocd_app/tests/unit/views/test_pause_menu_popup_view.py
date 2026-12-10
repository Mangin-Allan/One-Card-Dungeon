"""The pause menu, described by nodes: same behavior, partial redraws without any rect in the view."""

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
from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel
from ocd_app.views.game.PauseMenuPopupView import PauseMenuPopupView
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


def make_menu(screen: Surface, *, saved: bool = False) -> tuple[PauseMenuPopupView, MagicMock, MagicMock]:
    navigation = MagicMock(spec=NavigationManager)
    navigation.theme = Theme()
    on_resume = MagicMock()
    popup = PauseMenuPopupView(navigation.theme, PauseMenuViewModel(navigation, lambda: saved, on_resume))
    navigation.current_view = PopupScreen(screen, navigation, popup)
    return popup, navigation, on_resume


def test_the_menu_pushes_only_what_changes(screen: Surface) -> None:
    popup, navigation, _ = make_menu(screen)
    resume, save, _ = (button.rect.center for button in popup.buttons)

    with UpdateSpy(screen) as spy:
        updates = play(navigation.current_view, spy, [
            motion(resume),
            motion((resume[0] + 1, resume[1])),  # same button: nothing to redraw
            motion(save),
            click(save),  # the save fails: the message appears
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)
    assert popup.view_model.message.value.value == "save_failed"


def test_escape_and_resume_close_the_menu(screen: Surface) -> None:
    popup, navigation, on_resume = make_menu(screen)

    navigation.current_view.handle_event(key(pygame.K_ESCAPE))
    navigation.current_view.handle_event(click(popup.buttons[0].rect.center))

    assert on_resume.call_count == 2
    navigation.goto.assert_not_called()


def test_a_closed_menu_keeps_no_binding(screen: Surface) -> None:
    popup, navigation, _ = make_menu(screen)
    message = popup.view_model.message
    assert message.subscriber_count == 1

    navigation.current_view.dispose()

    assert message.subscriber_count == 0
