from collections.abc import Iterator

import pygame
import pytest
from ocd_app.services.ResponsiveDisplay import ResponsiveDisplay
from pygame import Rect

BASE = (600, 466)
RED = (255, 0, 0)


@pytest.fixture
def display() -> Iterator[ResponsiveDisplay]:
    pygame.init()
    pygame.display.set_mode(BASE, pygame.RESIZABLE)
    responsive = ResponsiveDisplay(BASE)
    responsive.install()
    yield responsive
    responsive.uninstall()
    pygame.quit()


def resize_window(display: ResponsiveDisplay, size: tuple[int, int]) -> bool:
    pygame.display.set_mode(size, pygame.RESIZABLE)
    return display.resize()


@pytest.mark.parametrize(
    ("window", "canvas"),
    [
        ((600, 466), (600, 466)),
        ((1200, 932), (600, 466)),  # same shape, twice bigger
        ((1600, 932), (800, 466)),  # wider: the canvas gets wider
        ((600, 620), (600, 620)),  # taller: the canvas gets taller
        ((1200, 1240), (600, 620)),
    ],
)
def test_the_canvas_takes_the_shape_of_the_window(window: tuple[int, int], canvas: tuple[int, int]) -> None:
    assert ResponsiveDisplay.canvas_size_for(window, BASE) == canvas


def test_a_new_shape_gives_a_new_canvas(display: ResponsiveDisplay) -> None:
    assert resize_window(display, (1600, 932))
    assert display.canvas.get_size() == (800, 466)


def test_the_same_shape_bigger_keeps_the_canvas(display: ResponsiveDisplay) -> None:
    assert not resize_window(display, (1200, 932))
    assert display.canvas.get_size() == BASE


def test_the_old_content_stays_centered_in_the_new_canvas(display: ResponsiveDisplay) -> None:
    display.canvas.fill(RED, Rect(299, 232, 2, 2))  # the center of the 600x466 canvas

    resize_window(display, (1600, 932))

    assert display.canvas.get_at((399, 232))[:3] == RED


def test_the_canvas_fills_the_whole_window(display: ResponsiveDisplay) -> None:
    resize_window(display, (1600, 932))
    display.canvas.fill(RED)

    pygame.display.update()

    window = pygame.display.get_surface()
    assert window.get_at((0, 0))[:3] == RED
    assert window.get_at((1599, 931))[:3] == RED


def test_an_updated_region_is_scaled_into_the_window(display: ResponsiveDisplay) -> None:
    resize_window(display, (1200, 932))
    display.canvas.fill(RED, Rect(10, 10, 1, 1))

    pygame.display.update(Rect(10, 10, 1, 1))

    assert pygame.display.get_surface().get_at((21, 21))[:3] == RED


def test_a_mouse_position_is_converted_to_the_canvas(display: ResponsiveDisplay) -> None:
    resize_window(display, (1600, 932))
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(400, 100), button=1)

    assert display.map_event(event).pos == (200, 50)


def test_a_mouse_wheel_gets_the_position_of_the_mouse_on_the_canvas(
    display: ResponsiveDisplay, monkeypatch: pytest.MonkeyPatch
) -> None:
    resize_window(display, (1600, 932))
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (400, 100))  # in the window
    event = pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1)

    mapped = display.map_event(event)

    assert mapped.pos == (200, 50)
    assert mapped.y == -1

def test_other_events_are_untouched(display: ResponsiveDisplay) -> None:
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a)

    assert display.map_event(event) is event


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_the_window_can_not_get_smaller_than_the_base_size(display: ResponsiveDisplay) -> None:
    window = pygame.Window.from_display_module()

    window.size = (300, 600)

    assert window.size == (600, 600)


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_the_window_can_still_get_bigger(display: ResponsiveDisplay) -> None:
    window = pygame.Window.from_display_module()

    window.size = (900, 700)

    assert window.size == (900, 700)
