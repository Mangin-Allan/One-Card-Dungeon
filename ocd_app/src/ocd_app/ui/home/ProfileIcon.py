"""The round icon of a player in the main menu, circled in gold for the leader of the party."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class ProfileIcon(Node):
    """
    The round icon of a player, circled in gold for the leader of the party.

    Only the disc reacts to the mouse (not the corners of the rectangle): hovering it lights it up,
    a click calls ``on_click``. The rectangle holds the gold ring.

    Attributes:
        RADIUS (int): The radius of the disc.
        RING_GAP (int): The space between the disc and the gold ring.
        RING_WIDTH (int): The thickness of the gold ring.
        SIZE (int): The side of the rectangle, ring included.
        on_click (Callable[[], object]): Called when the icon is clicked.
    """

    RADIUS: int = 22
    RING_GAP: int = 4
    RING_WIDTH: int = 3
    SIZE: int = 2 * (RADIUS + RING_GAP + RING_WIDTH)
    interactive = True

    def __init__(self, theme: Theme, on_click: Callable[[], object]) -> None:
        """
        Create the icon.

        Args:
            theme (Theme): The graphic charter.
            on_click (Callable[[], object]): Called when the icon is clicked.
        """
        super().__init__(width=self.SIZE, height=self.SIZE)
        self.theme = theme
        self.on_click = on_click
        self.leader = False

    def set_leader(self, leader: bool) -> None:
        """Circle the icon in gold (or not)."""
        if leader != self.leader:
            self.leader = leader
            self.invalidate()

    def hit_test(self, position: tuple[int, int]) -> Node | None:
        """Only the disc is targeted."""
        if not self.visible:
            return None
        x, y = position
        cx, cy = self.rect.center
        return self if (x - cx) ** 2 + (y - cy) ** 2 <= self.RADIUS**2 else None

    def on_hover_changed(self) -> None:
        self.invalidate()

    def handle_event(self, event: Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.on_click()
            return True
        return False

    def draw(self, surface: Surface) -> None:
        theme = self.theme
        x, y = self.rect.center
        fill = theme.CUIVRE if self.hovered else theme.FER_NOIR
        border = theme.CUIVRE_CLAIR if self.hovered else theme.CUIVRE
        if self.leader:
            pygame.draw.circle(surface, theme.OR, (x, y), self.RADIUS + self.RING_GAP, self.RING_WIDTH)
        pygame.draw.circle(surface, fill, (x, y), self.RADIUS)
        pygame.draw.circle(surface, border, (x, y), self.RADIUS, 1)
        pygame.draw.circle(surface, theme.OS_CLAIR, (x, y - 6), 5)
        pygame.draw.ellipse(surface, theme.OS_CLAIR, Rect(x - 10, y + 1, 20, 12))
