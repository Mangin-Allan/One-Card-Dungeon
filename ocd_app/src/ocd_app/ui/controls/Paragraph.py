"""A text on several lines, wrapped to the width of its rectangle."""

from __future__ import annotations

from typing import Literal

from ocd_app.components.TextLayout import wrap_text
from ocd_app.services.Themes import Color, Theme
from ocd_app.ui.Node import Node, Prop
from pygame.rect import Rect
from pygame.surface import Surface


class Paragraph(Node):
    """
    A text wrapped to the width of the rectangle (cut at the spaces, or between two characters for a word longer than the width),
    each line centered, the block centered vertically (or against the top, ``valign="top"``).
    It is not cut when it is too high.

    Attributes:
        lines (tuple[str, ...]): The lines shown, after wrapping.
    """

    def __init__(
        self,
        theme: Theme,
        text: Prop[str],
        *,
        size: int,
        color: Color,
        width: int | None = None,
        height: int | None = None,
        valign: Literal["top", "center"] = "center",
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create a paragraph.

        Args:
            theme (Theme): Gives the font.
            text (Prop[str]): The text, fixed or followed from the view model.
            size (int): The size of the font, in pixels.
            color (Color): The color of the text.
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
            valign (Literal["top", "center"]): Where the block of lines is placed vertically.
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        super().__init__(width=width, height=height, visible=visible)
        self._font = theme.get_font(size)
        self._color = color
        self._valign = valign
        self._text = ""
        self.lines: tuple[str, ...] = ()
        self._surfaces: list[Surface] = []
        self.bind_prop(text, self.set_text)

    @property
    def text(self) -> str:
        """The text shown."""
        return self._text

    def set_text(self, text: str) -> None:
        """Show another text."""
        if text != self._text:
            self._text = text
            self._wrap()

    def on_arranged(self) -> None:
        self._wrap()  # the width may have changed

    def _wrap(self) -> None:
        self.invalidate()  # where the old lines were
        self.lines = wrap_text(self._text, self._font, self.rect.width) if self.rect.width else ()
        self._surfaces = [self._font.render(line, False, self._color) for line in self.lines]
        self.invalidate()

    def _line_rects(self) -> list[Rect]:
        line_height = self._font.get_linesize()
        if self._valign == "top":
            top = self.rect.top
        else:
            top = self.rect.centery - len(self._surfaces) * line_height // 2
        return [
            line.get_rect(midtop=(self.rect.centerx, top + index * line_height))
            for index, line in enumerate(self._surfaces)
        ]

    def bounds(self) -> Rect:
        """The rectangle and the lines, which may go beyond it."""
        return self.rect.unionall(self._line_rects()) if self._surfaces else self.rect

    def draw(self, surface: Surface) -> None:
        for line, rect in zip(self._surfaces, self._line_rects(), strict=True):
            surface.blit(line, rect)
