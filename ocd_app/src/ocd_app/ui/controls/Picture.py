"""A surface drawn at the top left corner of its rectangle."""

from __future__ import annotations

from pygame.rect import Rect
from pygame.surface import Surface

from ocd_app.ui.Node import Node, Prop


class Picture(Node):
    """
    A surface drawn as it is (not scaled), at the top left corner of the rectangle,
    or at its center with ``centered``.
    """

    def __init__(
        self,
        surface: Prop[Surface],
        *,
        centered: bool = False,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        super().__init__(width=width, height=height)
        self.centered = centered
        self._surface: Surface | None = None
        self.bind_prop(surface, self.set_surface)

    def set_surface(self, surface: Surface) -> None:
        """Show another surface."""
        if surface is self._surface:
            return
        self.invalidate()
        self._surface = surface
        self.invalidate()

    def bounds(self) -> Rect:
        """The rectangle of the picture and of the surface, which may be larger."""
        if self._surface is None:
            return self.rect
        return self.rect.union(self._surface_rect(self._surface))

    def _surface_rect(self, surface: Surface) -> Rect:
        if self.centered:
            return surface.get_rect(center=self.rect.center)
        return surface.get_rect(topleft=self.rect.topleft)

    def draw(self, surface: Surface) -> None:
        if self._surface is not None:
            surface.blit(self._surface, self._surface_rect(self._surface))
