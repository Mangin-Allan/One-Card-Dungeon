from collections.abc import Iterator

import pygame
import pytest
from ocd_app.services.StretchedDisplay import StretchedDisplay
from pygame import Rect

CANVAS = (600, 466)
RED = (255, 0, 0)


@pytest.fixture
def display() -> Iterator[StretchedDisplay]:
    pygame.init()
    pygame.display.set_mode((1200, 466))  # twice as wide: the image is stretched
    stretched = StretchedDisplay(CANVAS)
    stretched.install()
    yield stretched
    stretched.uninstall()
    pygame.quit()


def test_the_views_draw_on_a_canvas_of_fixed_size(display: StretchedDisplay) -> None:
    assert display.canvas.get_size() == CANVAS


def test_the_canvas_fills_the_whole_window(display: StretchedDisplay) -> None:
    display.canvas.fill(RED)

    pygame.display.update()

    window = pygame.display.get_surface()
    assert window.get_at((0, 0))[:3] == RED
    assert window.get_at((1199, 465))[:3] == RED


def test_an_updated_region_is_stretched_to_the_window(display: StretchedDisplay) -> None:
    display.canvas.fill(RED, Rect(10, 10, 1, 1))

    pygame.display.update(Rect(10, 10, 1, 1))

    assert pygame.display.get_surface().get_at((21, 10))[:3] == RED


def test_a_mouse_position_is_converted_to_the_canvas(display: StretchedDisplay) -> None:
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(400, 100), button=1)

    assert display.map_event(event).pos == (200, 100)


def test_other_events_are_untouched(display: StretchedDisplay) -> None:
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a)

    assert display.map_event(event) is event


def test_a_resize_shows_the_whole_canvas_at_once(display: StretchedDisplay) -> None:
    display.canvas.fill(RED)
    window = pygame.display.set_mode((300, 300), pygame.RESIZABLE)

    display.resize()

    assert window.get_at((299, 299))[:3] == RED
