"""The pause menu, described by nodes: same behavior, partial redraws without any rect in the view."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator
from unittest.mock import MagicMock

import pygame
import pytest
from fakes.PopupScreen import PopupScreen
from pygame import Surface
from pygame.rect import Rect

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
from ocd_app.ui.Node import Node
from ocd_app.ui.tutorial.TutorialBody import TutorialBody
from ocd_app.ui.tutorial.TutorialTooltipPosition import TutorialTooltipPosition
from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel
from ocd_app.views.game.PauseMenuPopupView import PauseMenuPopupView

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


def make_menu(
    screen: Surface,
    *,
    saved: bool = False,
    tutorial_targets: dict[str, tuple[Node, ...]] | None = None,
) -> tuple[PauseMenuPopupView, MagicMock, MagicMock]:
    navigation = MagicMock(spec=NavigationManager)
    navigation.theme = Theme()
    on_resume = MagicMock()
    popup = PauseMenuPopupView(
        navigation.theme,
        PauseMenuViewModel(navigation, lambda: saved, on_resume),
        tutorial_targets,
    )
    navigation.current_view = PopupScreen(screen, navigation, popup)
    return popup, navigation, on_resume


def test_the_menu_pushes_only_what_changes(screen: Surface) -> None:
    popup, navigation, _ = make_menu(screen)
    resume, _, save, _ = (button.rect.center for button in popup.buttons)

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


def test_rules_button_opens_a_scrollable_tutorial(screen: Surface) -> None:
    popup, navigation, _ = make_menu(screen)

    navigation.current_view.handle_event(click(popup.buttons[1].rect.center))

    assert popup.view_model.tutorial_step.value == 0
    tutorial_body = next(node for node in popup.content.walk() if isinstance(node, TutorialBody))
    assert tutorial_body.list_box.items


def test_tutorial_tooltip_avoids_a_target_when_a_corner_is_free(screen: Surface) -> None:
    target = Node()
    target.arrange(Rect(0, 400, 100, 80))
    popup, _, _ = make_menu(screen, tutorial_targets={"map": (target,)})

    popup.view_model.start_tutorial()

    placement = next(node for node in popup.content.walk() if isinstance(node, TutorialTooltipPosition))
    tooltip = placement.children[0]
    assert screen.get_rect().contains(tooltip.rect)
    assert not tooltip.rect.colliderect(target.rect)


def test_tutorial_tooltip_can_be_dragged_by_its_header(screen: Surface) -> None:
    popup, navigation, _ = make_menu(screen)
    popup.view_model.start_tutorial()
    placement = next(node for node in popup.content.walk() if isinstance(node, TutorialTooltipPosition))
    before = placement.children[0].rect.copy()

    navigation.current_view.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN,
            button=1,
            pos=(before.left + 20, before.top + 20),
        )
    )
    navigation.current_view.handle_event(
        pygame.event.Event(
            pygame.MOUSEMOTION,
            pos=(before.left + 120, before.top + 100),
            rel=(100, 80),
            buttons=(1, 0, 0),
        )
    )
    navigation.current_view.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            button=1,
            pos=(before.left + 120, before.top + 100),
        )
    )

    moved = placement.children[0].rect
    assert moved.topleft == (before.left + 100, before.top + 80)
    assert screen.get_rect().contains(moved)


def test_dragging_tutorial_tooltip_keeps_it_inside_the_screen(screen: Surface) -> None:
    popup, navigation, _ = make_menu(screen)
    popup.view_model.start_tutorial()
    placement = next(node for node in popup.content.walk() if isinstance(node, TutorialTooltipPosition))
    tooltip = placement.children[0]

    navigation.current_view.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN,
            button=1,
            pos=(tooltip.rect.left + 20, tooltip.rect.top + 20),
        )
    )
    navigation.current_view.handle_event(
        pygame.event.Event(
            pygame.MOUSEMOTION,
            pos=(-500, -500),
            rel=(-500, -500),
            buttons=(1, 0, 0),
        )
    )
    navigation.current_view.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(-500, -500))
    )

    assert screen.get_rect().contains(tooltip.rect)


def test_tutorial_body_wraps_between_words() -> None:
    body = TutorialBody(Theme(), "short words must not be split across lines")
    body.arrange(Rect(0, 0, 180, 120))

    lines = tuple(row.text for row in body.list_box.items)
    assert len(lines) > 1
    assert " ".join(lines) == "short words must not be split across lines"


def test_a_closed_menu_keeps_no_binding(screen: Surface) -> None:
    popup, navigation, _ = make_menu(screen)
    message = popup.view_model.message
    assert message.subscriber_count == 1

    navigation.current_view.dispose()

    assert message.subscriber_count == 0
