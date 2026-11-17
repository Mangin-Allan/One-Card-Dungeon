from collections.abc import Iterator

import pygame
import pytest
from ocd_app.services.RedrawDebugger import RedrawDebugger
from pygame import Rect


@pytest.fixture
def pushed(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[tuple[object, ...]]]:
    """What the debugger gives to the real pygame.display.update, call by call."""
    calls: list[tuple[object, ...]] = []
    monkeypatch.setattr(pygame.display, "update", lambda *args: calls.append(args))
    debugger = RedrawDebugger(enabled=False, log=False)
    debugger.install()
    yield calls
    debugger.uninstall()


def test_a_full_update_is_passed_without_argument(pushed: list[tuple[object, ...]]) -> None:
    # pygame-ce ignores update(None): "everything" has to stay update().
    pygame.display.update()

    assert pushed == [()]


def test_a_partial_update_is_passed_as_is(pushed: list[tuple[object, ...]]) -> None:
    rect = Rect(1, 2, 3, 4)

    pygame.display.update(rect)

    assert pushed == [(rect,)]
