import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
from ocd_app.components.Button import Button
from ocd_app.services.Themes import Theme

RECT: pygame.Rect = pygame.Rect(10, 10, 100, 50)
INSIDE: tuple[int, int] = (50, 30)
OUTSIDE: tuple[int, int] = (500, 500)


def make_button(calls: list[str]) -> Button:
    return Button(RECT, Theme(), "Go", lambda: calls.append("clicked"))


def test_click_inside_calls_the_callback() -> None:
    calls: list[str] = []
    assert make_button(calls).click(INSIDE)
    assert calls == ["clicked"]


def test_click_outside_does_nothing() -> None:
    calls: list[str] = []
    assert not make_button(calls).click(OUTSIDE)
    assert calls == []


def test_disabled_button_ignores_clicks() -> None:
    calls: list[str] = []
    button: Button = make_button(calls)
    button.enabled = False
    assert not button.click(INSIDE)
    assert calls == []


def test_a_disabled_button_still_shows_that_it_is_selected() -> None:
    def background(button: Button) -> tuple[int, int, int]:
        surface = pygame.Surface((120, 70))
        button.draw(surface)
        return surface.get_at((15, 15))[:3]

    button: Button = make_button([])
    button.enabled = False
    greyed = background(button)
    button.selected = True

    assert background(button) != greyed
    assert background(button) == background(Button(RECT, Theme(), "Go", lambda: None, primary=True))


def test_a_long_label_stays_inside_the_button() -> None:
    pygame.init()
    button = Button(pygame.Rect(40, 10, 90, 32), Theme(), "Soigner (PV : 3/6)", lambda: None)
    surface = pygame.Surface((170, 52))
    surface.fill((1, 2, 3))

    button.draw(surface)

    outside = [
        (x, y)
        for x in range(surface.get_width())
        for y in range(surface.get_height())
        if not button.rect.collidepoint(x, y) and surface.get_at((x, y))[:3] != (1, 2, 3)
    ]
    assert outside == []
