import os
from collections.abc import Iterator

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from ocd_app.components.Button import Button
from ocd_app.views.EndGameView import EndGameView
from ocd_app.views.TemporaryView import TemporaryView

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


def make_view(
    screen: pygame.Surface, monkeypatch: pytest.MonkeyPatch, won: bool, calls: list[str]
) -> EndGameView:
    """Create a popup whose actions write "replay" or "menu" in calls instead of changing view."""
    monkeypatch.setattr(EndGameView, "_replay", lambda _self: calls.append("replay"))
    monkeypatch.setattr(EndGameView, "_menu", lambda _self: calls.append("menu"))
    navigator: NavigationManager = NavigationManager(TemporaryView, screen, Theme())
    return EndGameView(screen, navigator, won, level=1)


def test_click_buttons_run_their_actions(screen: pygame.Surface, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    view: EndGameView = make_view(screen, monkeypatch, True, calls)
    replay_button: Button = view.buttons[0]
    menu_button: Button = view.buttons[1]
    click(view, replay_button.rect.center)
    click(view, menu_button.rect.center)
    assert calls == ["replay", "menu"]


def test_click_outside_buttons_does_nothing(screen: pygame.Surface, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    view: EndGameView = make_view(screen, monkeypatch, True, calls)
    click(view, (5, 5))
    assert calls == []


def test_enter_plays_primary_action_and_escape_goes_to_menu(screen: pygame.Surface, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    view: EndGameView = make_view(screen, monkeypatch, False, calls)
    press_key(view, pygame.K_RETURN)
    press_key(view, pygame.K_ESCAPE)
    assert calls == ["replay", "menu"]


def test_draw_darkens_the_backdrop(screen: pygame.Surface, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    view: EndGameView = make_view(screen, monkeypatch, True, calls)
    view.backdrop.fill((200, 200, 200))
    view.draw()
    pixel: pygame.Color = screen.get_at((5, 5))  # a corner, outside the popup
    assert pixel.r < 200
    assert pixel.g < 200
    assert pixel.b < 200


def test_replay_leaves_the_popup_without_drawing_over_the_new_view(
    screen: pygame.Surface,
) -> None:
    navigator: NavigationManager = NavigationManager(TemporaryView, screen, Theme())
    view: EndGameView = EndGameView(screen, navigator, won=True)
    navigator.current_view = view
    click(view, view.buttons[0].rect.center)
    assert isinstance(navigator.current_view, TemporaryView)
