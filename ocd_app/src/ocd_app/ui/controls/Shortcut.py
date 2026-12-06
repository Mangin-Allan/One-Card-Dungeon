"""A key that runs an action, wherever the mouse is."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from pygame.event import Event

from ocd_app.ui.Node import Node


class Shortcut(Node):
    """
    An invisible node that runs an action when a key is pressed (Escape closes a popup...).

    Attributes:
        key (int): The pygame key code.
        action (Callable[[], None]): What the key does.
    """

    def __init__(self, key: int, action: Callable[[], None]) -> None:
        super().__init__(width=0, height=0)
        self.key = key
        self.action = action

    def handle_event(self, event: Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key == self.key:
            self.action()
            return True
        return False
