"""A line of text, centered in its rectangle."""

from __future__ import annotations

from pygame.rect import Rect
from pygame.surface import Surface

from ocd_app.services.Themes import Color, Theme
from ocd_app.ui.Node import Node, Prop


class Label(Node):
    """
    A line of text centered in its rectangle. It may be wider than its rectangle: it is not cut.

    The text is rendered once per change, not at each drawing.

    Attributes:
        text (str): The text shown (empty: nothing is drawn).
        color (Color): The color of the text.
    """

    def __init__(
        self,
        theme: Theme,
        text: Prop[str],
        *,
        size: int,
        color: Prop[Color],
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        """
        Create a label.

        Args:
            theme (Theme): Gives the font.
            text (Prop[str]): The text, fixed or followed from the view model.
            size (int): The size of the font, in pixels.
            color (Prop[Color]): The color, fixed or followed from the view model.
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
        """
        super().__init__(width=width, height=height)
        self._font = theme.get_font(size)
        self._text = ""
        self._color: Color = (0, 0, 0)
        self._surface: Surface | None = None
        self.bind_prop(color, self.set_color)
        self.bind_prop(text, self.set_text)

    @property
    def text(self) -> str:
        """The text shown."""
        return self._text

    def set_text(self, text: str) -> None:
        """Show another text (nothing happens if it is the same)."""
        if text != self._text:
            self._change(text, self._color)

    def set_color(self, color: Color) -> None:
        """Draw the text in another color (nothing happens if it is the same)."""
        if color != self._color:
            self._change(self._text, color)

    def _change(self, text: str, color: Color) -> None:
        self.invalidate()  # where the old text was: it may be wider than the new one
        self._text, self._color = text, color
        self._surface = self._font.render(text, False, color) if text else None
        self.invalidate()

    def bounds(self) -> Rect:
        """The rectangle of the label and of its text, which may go beyond it."""
        if self._surface is None:
            return self.rect
        return self.rect.union(self._text_rect(self._surface))

    def _text_rect(self, surface: Surface) -> Rect:
        return surface.get_rect(center=self.rect.center)

    def draw(self, surface: Surface) -> None:
        """Draw the text at the center of the rectangle."""
        if self._surface is not None:
            surface.blit(self._surface, self._text_rect(self._surface))
