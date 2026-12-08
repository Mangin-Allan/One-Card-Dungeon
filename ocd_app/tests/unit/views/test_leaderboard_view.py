"""The leaderboard screen, described by nodes."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator

import pygame
import pytest
from ocd_app.services.RedrawCheck import UpdateSpy, click, key, make_view, motion, play
from ocd_app.views.HomeView import HomeView
from ocd_app.views.LeaderboardView import LeaderboardView
from pygame.surface import Surface


@pytest.fixture
def screen(i18n_service: object) -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode((600, 466))
    yield surface
    pygame.quit()


def make_leaderboard(screen: Surface) -> LeaderboardView:
    view = make_view(screen, LeaderboardView)
    assert isinstance(view, LeaderboardView)
    return view


def test_an_empty_leaderboard_says_so_in_its_table(screen: Surface) -> None:
    view = make_leaderboard(screen)

    assert view.empty_message.visible
    assert view.table.rect.contains(view.empty_message.rect)
    assert view.table.rect.right <= screen.get_width() - LeaderboardView.MARGIN


def test_the_scores_replace_the_empty_message(screen: Surface) -> None:
    view = make_leaderboard(screen)

    view.view_model.entries.value = ("alice 120", "bob 80")
    view.update(16)

    assert not view.empty_message.visible


def test_escape_and_the_back_button_open_the_main_menu(screen: Surface) -> None:
    view = make_leaderboard(screen)
    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [motion(view.back_button.rect.center), motion((5, 5))])
    assert all(rects for rects in updates)

    view.handle_event(key(pygame.K_ESCAPE))
    assert isinstance(view.navigation_manager.current_view, HomeView)

    view = make_leaderboard(screen)
    view.handle_event(click(view.back_button.rect.center))
    assert isinstance(view.navigation_manager.current_view, HomeView)
    assert view.view_model.entries.subscriber_count == 0
