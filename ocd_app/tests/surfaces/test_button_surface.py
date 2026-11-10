import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from ocd_app.services.Theme import Theme
from ocd_app.surfaces.ButtonSurface import ButtonSurface

RECT: pygame.Rect = pygame.Rect(10, 10, 100, 50)
INSIDE: tuple[int, int] = (50, 30)
OUTSIDE: tuple[int, int] = (500, 500)


def event(kind: int, pos: tuple[int, int]) -> pygame.event.Event:
    return pygame.event.Event(kind, pos=pos, button=1)


def test_click_is_press_then_release_inside() -> None:
    button: ButtonSurface = ButtonSurface(Theme(), "Go", RECT)
    assert not button.handle_event(event(pygame.MOUSEBUTTONDOWN, INSIDE))
    assert button.handle_event(event(pygame.MOUSEBUTTONUP, INSIDE))


def test_release_outside_is_not_a_click() -> None:
    button: ButtonSurface = ButtonSurface(Theme(), "Go", RECT)
    button.handle_event(event(pygame.MOUSEBUTTONDOWN, INSIDE))
    assert not button.handle_event(event(pygame.MOUSEBUTTONUP, OUTSIDE))


def test_release_without_press_is_not_a_click() -> None:
    button: ButtonSurface = ButtonSurface(Theme(), "Go", RECT)
    assert not button.handle_event(event(pygame.MOUSEBUTTONUP, INSIDE))


def test_state_follows_mouse() -> None:
    button: ButtonSurface = ButtonSurface(Theme(), "Go", RECT)
    assert button.state == "rest"
    button.handle_event(event(pygame.MOUSEMOTION, INSIDE))
    assert button.state == "hover"
    button.handle_event(event(pygame.MOUSEBUTTONDOWN, INSIDE))
    assert button.state == "pressed"
    button.handle_event(event(pygame.MOUSEBUTTONUP, INSIDE))
    assert button.state == "hover"
    button.handle_event(event(pygame.MOUSEMOTION, OUTSIDE))
    assert button.state == "rest"


def test_unknown_variant_is_refused() -> None:
    with pytest.raises(ValueError):
        ButtonSurface(Theme(), "Go", RECT, "nope")
