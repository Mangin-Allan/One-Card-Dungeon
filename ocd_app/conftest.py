"""Fixtures shared by every test of the app: tests/ and templates/."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator

import pygame
import pytest
from pygame import Surface

SCREEN_SIZE: tuple[int, int] = (640, 480)


@pytest.fixture
def screen() -> Iterator[Surface]:
    """A display surface of the app size, on the dummy video driver."""
    pygame.init()
    surface = pygame.display.set_mode(SCREEN_SIZE)
    yield surface
    pygame.quit()
