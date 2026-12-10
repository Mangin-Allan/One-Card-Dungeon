"""A line of text, centered (or against an edge) in its rectangle."""

from __future__ import annotations

from typing import Literal

from ocd_app.services.Themes import Color, Theme
from ocd_app.ui.Node import Node, Prop
from pygame.rect import Rect
from pygame.surface import Surface

TextAlign = Literal["left", "center", "right"]


class Label(Node):
    """
    A line of text, centered vertically in its rectangle, and horizontally centered or against
    its left or right edge. A text larger than the rectangle is cut at its edges: the label never
    draws outside it (a cut text means the text is too long or the rectangle too small).

    The text is rendered once per change, not at each drawing.

    Attributes:
        text (str): The text shown (empty: nothing is drawn).
        color (Color): The color of the text.
        align (TextAlign): Where the text is placed horizontally.
    """

    def __init__(
        self,
        theme: Theme,
        text: Prop[str],
        *,
        size: int,
        color: Prop[Color],
        align: TextAlign = "center",
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create a label.

        Args:
            theme (Theme): Gives the font.
            text (Prop[str]): The text, fixed or followed from the view model.
            size (int): The size of the font, in pixels.
            color (Prop[Color]): The color, fixed or followed from the view model.
            align (TextAlign): Where the text is placed horizontally.
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        super().__init__(width=width, height=height, visible=visible)
        self.align: TextAlign = align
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
        self._text, self._color = text, color
        self._surface = self._font.render(text, False, color) if text else None
        self.invalidate()

    def _text_rect(self, surface: Surface) -> Rect:
        if self.align == "left":
            return surface.get_rect(midleft=self.rect.midleft)
        if self.align == "right":
            return surface.get_rect(midright=self.rect.midright)
        return surface.get_rect(center=self.rect.center)

    def draw(self, surface: Surface) -> None:
        """Draw the text in the rectangle."""
        if self._surface is None:
            return
        previous_clip = surface.get_clip()
        surface.set_clip(self.rect.clip(previous_clip))
        surface.blit(self._surface, self._text_rect(self._surface))
        surface.set_clip(previous_clip)
