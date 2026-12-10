"""The views must push to the display every pixel they change, and nothing else.

For each event, the screen is compared before and after (see services.RedrawCheck):
every changed pixel has to be inside a region given to pygame.display.update, and
an event that does not alter the view (a move inside the same button) must not
update the display.
"""

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator

import pygame
import pytest
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.RedrawCheck import (
    UpdateSpy,
    click,
    is_full_screen,
    make_view,
    motion,
    play,
)
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.views.EndGameView import EndGameView
from ocd_app.views.HomeView import HomeView
from ocd_app.views.NewGameView import NewGameView
from pygame import Rect, Surface

SCREEN_SIZE: tuple[int, int] = (640, 480)
ASSETS_DIRECTORY = Path(__file__).resolve().parents[3] / "assets"


@pytest.fixture(autouse=True)
def translations(i18n_service: object) -> None:
    """Provide in-memory labels without loading translation assets."""


@pytest.fixture
def screen() -> Iterator[Surface]:
    """A display surface of the app size, on the dummy video driver."""
    pygame.init()
    AssetManager.instance(str(ASSETS_DIRECTORY))
    surface = pygame.display.set_mode(SCREEN_SIZE)
    yield surface
    pygame.quit()


def test_home_view_pushes_only_what_changes(screen: Surface) -> None:
    view = make_view(screen, HomeView)
    assert isinstance(view, HomeView)
    centers = [button.rect.center for button in view.buttons]
    first_x, first_y = centers[0]
    profile = view.party_profiles.centers()[0]

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(centers[0]),
            motion((first_x + 1, first_y)),  # same button: nothing to redraw
            motion(centers[1]),
            motion(centers[4]),  # quit: blood splatter
            motion((5, 5)),
            motion(view.logout_button.rect.center),
            motion(profile),
            click(profile),  # the profile popup opens
            motion(centers[3]),  # under the popup: the menu does not react
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_new_game_view_pushes_only_what_changes(screen: Surface) -> None:
    view = make_view(screen, NewGameView)
    assert isinstance(view, NewGameView)
    centers = {
        label: next(node.rect.center for node in view.root.walk() if isinstance(node, ButtonNode) and node.label == label)
        for label in (">", "new_game_easy")
    }
    # the first "<" is the back button, the second one is the previous character of the first row
    left_arrow = [node.rect.center for node in view.root.walk() if isinstance(node, ButtonNode) and node.label == "<"][1]
    right_arrow, difficulty = centers[">"], centers["new_game_easy"]

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(left_arrow),
            motion((left_arrow[0] + 1, left_arrow[1])),  # same button: nothing to redraw
            click(left_arrow),
            click(right_arrow),
            click((5, 5)),  # no button: nothing to redraw
            motion(difficulty),
            click(difficulty),
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert updates[4] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_end_game_view_pushes_only_the_hovered_buttons(screen: Surface) -> None:
    view = make_view(screen, lambda surface, manager: EndGameView(surface, manager, True, 1))
    assert isinstance(view, EndGameView)
    first, second = view.buttons[0].rect.center, view.buttons[1].rect.center

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(first),
            motion((first[0] + 1, first[1])),  # same button: nothing to redraw
            motion(second),
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_refresh_rects_merges_and_clips_the_regions(screen: Surface) -> None:
    view = make_view(screen, NewGameView)

    with UpdateSpy(screen) as spy:
        view.refresh_rects([Rect(0, 0, 50, 50), Rect(40, 40, 50, 50), Rect(600, 450, 100, 100), Rect(900, 900, 5, 5)])

    assert sorted(spy.rects, key=lambda rect: rect.x) == [Rect(0, 0, 90, 90), Rect(600, 450, 40, 30)]


def test_refresh_rects_without_region_does_nothing(screen: Surface) -> None:
    view = make_view(screen, NewGameView)

    with UpdateSpy(screen) as spy:
        view.refresh_rects([])

    assert spy.rects == []
