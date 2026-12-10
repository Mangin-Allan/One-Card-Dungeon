"""A veil shown while a request runs in the background: it blocks the screen under it."""

from __future__ import annotations

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class Loading(Node):
    """
    A dark veil over the screen with a message and animated dots (the look of ``LoadingOverlay``).

    While it is shown, it takes every event: nothing can be clicked nor typed under it.
    Put it last in the tree, so it is drawn over everything and receives the keys first.

    Attributes:
        BOX_SIZE (tuple[int, int]): The size of the box of the message.
        DOT_MS (int): How long each step of the dots lasts.
        VEIL_ALPHA (int): How dark the veil is (0 to 255).
    """

    BOX_SIZE: tuple[int, int] = (320, 76)
    DOT_MS: int = 300
    VEIL_ALPHA: int = 180
    interactive = True

    def __init__(self, theme: Theme, message: Prop[str], *, visible: Prop[bool]) -> None:
        """
        Create the veil.

        Args:
            theme (Theme): The graphic charter.
            message (Prop[str]): What is waited for, fixed or followed from the view model.
            visible (Prop[bool]): Whether a request runs, followed from the view model.
        """
        self.theme = theme
        self._message = ""
        self._elapsed_ms = 0
        super().__init__(visible=visible)
        self.animated = True
        self.bind_prop(message, self.set_message)

    @property
    def text(self) -> str:
        """The text shown, with its dots."""
        return self._message + "." * self._dots()

    def set_message(self, message: str) -> None:
        """Show another message."""
        if message != self._message:
            self._message = message
            self.invalidate_box()

    def _dots(self) -> int:
        return (self._elapsed_ms // self.DOT_MS) % 4

    def box(self) -> Rect:
        """The box of the message, at the center of the veil."""
        return Rect((0, 0), self.BOX_SIZE).move_to(center=self.rect.center)

    def invalidate_box(self) -> None:
        """Redraw only the box (the veil under it does not change)."""
        root = self.root
        if root is not None and self.visible:
            root.add_dirty(self.box())

    def update(self, dt_ms: int) -> None:
        """Move the dots forward: only the box is redrawn when they change."""
        dots = self._dots()
        self._elapsed_ms += dt_ms
        if self._dots() != dots:
            self.invalidate_box()

    def hit_test(self, position: tuple[int, int]) -> Node | None:
        return self if self.visible and self.rect.collidepoint(position) else None

    def handle_event(self, event: Event) -> bool:
        """Nothing under the veil receives anything."""
        return True

    def draw(self, surface: Surface) -> None:
        veil = Surface(self.rect.size, pygame.SRCALPHA)
        veil.fill((*self.theme.CHARBON, self.VEIL_ALPHA))
        surface.blit(veil, self.rect)
        box = self.box()
        pygame.draw.rect(surface, self.theme.FER_NOIR, box)
        pygame.draw.rect(surface, self.theme.CUIVRE_CLAIR, box, 2)
        label = self.theme.get_font(self.theme.GRID * 2).render(self.text, False, self.theme.OS_CLAIR)
        surface.blit(label, label.get_rect(center=box.center))
