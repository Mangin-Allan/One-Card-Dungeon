"""A key that runs an action, wherever the mouse is."""

from __future__ import annotations

from collections.abc import Callable, Iterable

import pygame
from ocd_app.ui.Node import Node
from pygame.event import Event


class Shortcut(Node):
    """
    An invisible node that runs an action when a key is pressed (Escape closes a popup...).

    Attributes:
        keys (frozenset[int]): The pygame key codes (Enter and the Enter of the keypad...).
        action (Callable[[], object]): What the key does (its result is ignored).
    """

    def __init__(self, key: int | Iterable[int], action: Callable[[], object]) -> None:
        """
        Create a shortcut.

        Args:
            key (int | Iterable[int]): The key code, or several codes that do the same.
            action (Callable[[], object]): What the key does.
        """
        super().__init__(width=0, height=0)
        self.keys = frozenset((key,) if isinstance(key, int) else key)
        self.action = action

    def handle_event(self, event: Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key in self.keys:
            self.action()
            return True
        return False
