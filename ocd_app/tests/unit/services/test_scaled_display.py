from collections.abc import Iterator

import pygame
import pytest
from ocd_app.services.ScaledDisplay import ScaledDisplay
from pygame import Rect, Surface

LOGICAL = (600, 466)
RED = (255, 0, 0)


@pytest.fixture
def display() -> Iterator[ScaledDisplay]:
    pygame.init()
    pygame.display.set_mode((1200, 932))
    scaled = ScaledDisplay(LOGICAL)
    scaled.install()
    yield scaled
    scaled.uninstall()
    pygame.quit()


def test_views_draw_on_a_canvas_of_the_logical_size(display: ScaledDisplay) -> None:
    assert display.canvas.get_size() == LOGICAL


def test_updated_region_is_scaled_to_the_window(display: ScaledDisplay) -> None:
    display.canvas.fill(RED, Rect(10, 10, 1, 1))

    pygame.display.update(Rect(10, 10, 1, 1))

    window: Surface = pygame.display.get_surface()
    assert window.get_at((21, 21))[:3] == RED


def test_resize_keeps_the_ratio_with_bars(display: ScaledDisplay) -> None:
    window = pygame.display.set_mode((1600, 932))
    display.resize(window)
    display.canvas.fill(RED)

    pygame.display.update()

    assert window.get_at((100, 100))[:3] == (0, 0, 0)
    assert window.get_at((800, 466))[:3] == RED


def test_mouse_event_position_is_mapped_to_the_canvas(display: ScaledDisplay) -> None:
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(40, 60), button=1)

    mapped = display.map_event(event)

    assert mapped.pos == (20, 30)
    assert mapped.button == 1


def test_other_events_are_untouched(display: ScaledDisplay) -> None:
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a)

    assert display.map_event(event) is event


def test_uninstall_gives_back_the_pygame_functions() -> None:
    pygame.init()
    pygame.display.set_mode(LOGICAL)
    original = pygame.display.update
    scaled = ScaledDisplay(LOGICAL)
    scaled.install()
    scaled.uninstall()
    assert pygame.display.update is original
    pygame.quit()
