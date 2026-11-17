from collections.abc import Iterator

import pygame
import pytest
from ocd_app.services.WindowAspect import keep_aspect_ratio


@pytest.fixture(autouse=True)
def window() -> Iterator[None]:
    pygame.init()
    pygame.display.set_mode((600, 466), pygame.RESIZABLE)
    yield
    pygame.quit()


def test_without_x11_the_ratio_is_not_kept_and_nothing_breaks() -> None:
    # The tests run on the dummy video driver: there is no X11 window to give the hint to.
    assert not keep_aspect_ratio(600, 466)
