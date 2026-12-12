"""A line of text for a list box, highlighted when it is the current choice."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node
from pygame.event import Event
from pygame.surface import Surface


class TextRow(Node):
    """
    A row of a ``ListBox`` that shows a text; a click on it calls ``on_click``.

    Without ``on_click`` the row lets the mouse through (to the list, which scrolls with the wheel).

    Attributes:
        text (str): The text of the row.
        selected (bool): Whether the row is highlighted as the current choice.
        on_click (Callable[[], object] | None): Called when the row is clicked.
    """

    def __init__(
        self,
        theme: Theme,
        text: str,
        *,
        selected: bool = False,
        on_click: Callable[[], object] | None = None,
    ) -> None:
        """
        Create a row.

        Args:
            theme (Theme): The graphic charter.
            text (str): The text of the row.
            selected (bool): Whether the row is highlighted as the current choice.
            on_click (Callable[[], object] | None): Called when the row is clicked.
        """
        super().__init__()
        self.theme = theme
        self.text = text
        self.selected = selected
        self.on_click = on_click
        self.interactive = on_click is not None
        self._surface = theme.get_font(theme.GRID * 2).render(text, False, theme.OS_CLAIR)

    def handle_event(self, event: Event) -> bool:
        """A left click calls ``on_click``."""
        if self.on_click is not None and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.on_click()
            return True
        return False

    def draw(self, surface: Surface) -> None:
        if self.selected:
            pygame.draw.rect(surface, self.theme.FER_NOIR, self.rect)
        previous_clip = surface.get_clip()
        surface.set_clip(self.rect.clip(previous_clip))
        surface.blit(self._surface, self._surface.get_rect(midleft=(self.rect.left + 12, self.rect.centery)))
        surface.set_clip(previous_clip)
