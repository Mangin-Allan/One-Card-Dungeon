"""A panel drawn with the pixel frame of the game, under its children."""

from __future__ import annotations

from collections.abc import Iterable

from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.services.Themes import Color, Theme
from ocd_app.ui.Node import Node, Prop
from pygame.surface import Surface


class Panel(Node):
    """
    A panel with the double border of the game (``PixelFrame``): a table, a row of the settings,
    a popup...

    Attributes:
        theme (Theme): The colors of the corner decorations.
        fill (Color): The background color.
        border (Color): The color of the inner border.
        decorative_corners (bool): Whether the copper corner decorations are drawn (a popup).
    """

    def __init__(
        self,
        theme: Theme,
        *,
        fill: Color | None = None,
        border: Prop[Color] | None = None,
        decorative_corners: bool = False,
        blocks_mouse: bool = False,
        children: Iterable[Node] = (),
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create a panel.

        Args:
            theme (Theme): The graphic charter.
            fill (Color | None): The background color (FER_NOIR if not given).
            border (Prop[Color] | None): The color of the inner border (GRIS_BORD if not given),
                fixed or followed from the view model.
            decorative_corners (bool): Whether the copper corner decorations are drawn.
            blocks_mouse (bool): Whether the clicks on the panel stop there (a popup), instead of
                reaching what is under it.
            children (Iterable[Node]): The content of the panel.
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        self.theme = theme
        self.fill: Color = theme.FER_NOIR if fill is None else fill
        self.border: Color = theme.GRIS_BORD
        self.decorative_corners = decorative_corners
        self.interactive = blocks_mouse
        super().__init__(children=children, width=width, height=height, visible=visible)
        self.bind_prop(theme.GRIS_BORD if border is None else border, self.set_border)

    def set_border(self, border: Color) -> None:
        """Draw the inner border in another color (a focused field...)."""
        if border != self.border:
            self.border = border
            self.invalidate()

    def draw(self, surface: Surface) -> None:
        PixelFrame(self.rect, self.theme, self.fill, self.border, self.decorative_corners).draw(surface)
