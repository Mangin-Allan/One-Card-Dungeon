import os
from collections.abc import Iterator

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from ocd_app.services.Theme import Theme
from ocd_app.surfaces.ButtonSurface import ButtonSurface
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.views.EndGameView import EndGameView

SCREEN_SIZE: tuple[int, int] = (1280, 720)


@pytest.fixture
def screen() -> Iterator[pygame.Surface]:
    pygame.init()
    yield pygame.display.set_mode(SCREEN_SIZE)
    pygame.quit()


def click(view: EndGameView, position: tuple[int, int]) -> None:
    """Simulate a mouse click: move, press, release."""
    kinds: list[int] = [pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP]
    kind: int
    for kind in kinds:
        event: pygame.event.Event = pygame.event.Event(kind, pos=position, button=1)
        view.handle_event(event)


def press_key(view: EndGameView, key: int) -> None:
    event: pygame.event.Event = pygame.event.Event(pygame.KEYDOWN, key=key)
    view.handle_event(event)


def make_view(won: bool, calls: list[str]) -> EndGameView:
    """Create a popup whose callbacks write "replay" or "menu" in calls."""

    def on_replay() -> None:
        calls.append("replay")

    def on_menu() -> None:
        calls.append("menu")

    view_model: EndGameViewModel = EndGameViewModel(won, 1)
    return EndGameView(Theme(), SCREEN_SIZE, view_model, on_replay, on_menu)


def test_click_buttons_call_callbacks(screen: pygame.Surface) -> None:
    calls: list[str] = []
    view: EndGameView = make_view(True, calls)
    replay_button: ButtonSurface = view.buttons[0][1]
    menu_button: ButtonSurface = view.buttons[1][1]
    click(view, replay_button.rect.center)
    click(view, menu_button.rect.center)
    assert calls == ["replay", "menu"]


def test_click_outside_buttons_does_nothing(screen: pygame.Surface) -> None:
    calls: list[str] = []
    view: EndGameView = make_view(True, calls)
    click(view, (5, 5))
    assert calls == []


def test_enter_plays_primary_action_and_escape_goes_to_menu(screen: pygame.Surface) -> None:
    calls: list[str] = []
    view: EndGameView = make_view(False, calls)
    press_key(view, pygame.K_RETURN)
    press_key(view, pygame.K_ESCAPE)
    assert calls == ["replay", "menu"]


def test_draw_darkens_the_game_view_behind(screen: pygame.Surface) -> None:
    calls: list[str] = []
    view: EndGameView = make_view(True, calls)
    screen.fill((200, 200, 200))
    view.draw(screen)
    pixel: pygame.Color = screen.get_at((5, 5))  # a corner, outside the popup
    assert pixel.r < 200
    assert pixel.g < 200
    assert pixel.b < 200
