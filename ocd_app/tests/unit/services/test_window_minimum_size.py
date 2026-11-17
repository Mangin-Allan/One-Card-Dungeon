from collections.abc import Iterator

import pygame
import pytest
from ocd_app.services.WindowMinimumSize import set_minimum_size
from pygame._sdl2.video import Window


@pytest.fixture(autouse=True)
def window() -> Iterator[None]:
    pygame.init()
    pygame.display.set_mode((600, 466), pygame.RESIZABLE)
    yield
    pygame.quit()


def test_the_window_can_not_get_smaller_than_the_minimum() -> None:
    assert set_minimum_size((600, 466))

    Window.from_display_module().size = (200, 100)

    assert Window.from_display_module().size == (600, 466)


def test_the_window_can_still_get_bigger() -> None:
    set_minimum_size((600, 466))

    Window.from_display_module().size = (900, 700)

    assert Window.from_display_module().size == (900, 700)
