from collections.abc import Iterator

import pygame
import pytest
from ocd_app.services.LetterboxDisplay import LetterboxDisplay
from pygame import Rect

CANVAS = (600, 466)
RED = (255, 0, 0)
BLACK = (0, 0, 0)


@pytest.fixture
def display() -> Iterator[LetterboxDisplay]:
    pygame.init()
    pygame.display.set_mode((1600, 932))  # wider than 9/7: x2 with bars of 200 px on the sides
    letterbox = LetterboxDisplay(CANVAS)
    letterbox.install()
    yield letterbox
    letterbox.uninstall()
    pygame.quit()


def test_the_views_draw_on_a_canvas_of_fixed_size(display: LetterboxDisplay) -> None:
    assert display.canvas.get_size() == CANVAS


def test_the_canvas_keeps_its_ratio_with_black_bars(display: LetterboxDisplay) -> None:
    display.canvas.fill(RED)

    pygame.display.update()

    window = pygame.display.get_surface()
    assert window.get_at((100, 466))[:3] == BLACK
    assert window.get_at((1500, 466))[:3] == BLACK
    assert window.get_at((200, 0))[:3] == RED
    assert window.get_at((1399, 931))[:3] == RED


def test_an_updated_region_is_scaled_into_the_window(display: LetterboxDisplay) -> None:
    display.canvas.fill(RED, Rect(10, 10, 1, 1))

    pygame.display.update(Rect(10, 10, 1, 1))

    assert pygame.display.get_surface().get_at((221, 21))[:3] == RED


def test_a_mouse_position_is_converted_to_the_canvas(display: LetterboxDisplay) -> None:
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(400, 100), button=1)

    assert display.map_event(event).pos == (100, 50)


def test_a_click_in_a_bar_is_outside_the_canvas(display: LetterboxDisplay) -> None:
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(50, 100), button=1)

    assert not display.canvas.get_rect().collidepoint(display.map_event(event).pos)


def test_other_events_are_untouched(display: LetterboxDisplay) -> None:
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a)

    assert display.map_event(event) is event


def test_a_resize_shows_the_whole_canvas_at_once(display: LetterboxDisplay) -> None:
    display.canvas.fill(RED)
    window = pygame.display.set_mode((600, 800), pygame.RESIZABLE)  # taller: bars on top and bottom

    display.resize()

    assert window.get_at((300, 5))[:3] == BLACK
    assert window.get_at((300, 400))[:3] == RED


def test_the_bars_are_painted_after_a_resize_even_without_resize_call(display: LetterboxDisplay) -> None:
    window = pygame.display.set_mode((300, 400), pygame.RESIZABLE)
    window.fill((0, 255, 0))  # what SDL leaves in a new window: anything

    pygame.display.update(Rect(10, 10, 1, 1))

    assert window.get_at((150, 5))[:3] == BLACK


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_the_window_can_not_get_smaller_than_the_canvas(display: LetterboxDisplay) -> None:
    window = pygame.Window.from_display_module()

    window.size = (300, 600)

    assert window.size == (600, 600)


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_the_window_can_still_get_bigger(display: LetterboxDisplay) -> None:
    window = pygame.Window.from_display_module()

    window.size = (900, 700)

    assert window.size == (900, 700)
