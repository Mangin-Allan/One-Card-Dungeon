"""The panel of the other player, under the map in a game for two."""

from __future__ import annotations

import pygame
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.services.Themes import Theme
from ocd_app.surfaces.EntitySurface import EntitySurface
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Picture import Picture
from ocd_app.ui.game.GamePictures import ICON_SIZE, STAT_NAMES, die_picture, stat_icons
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable
from ocd_app.view_models.game.model.PartnerInfo import PartnerInfo
from ocd_app.view_models.game.model.Stats import Stats
from pygame.rect import Rect
from pygame.surface import Surface

NOBODY = PartnerInfo("", 0, Stats(0, 0, 0, 0), (0, 0, 0))  # shown by the hidden panel, when there is no partner


class PartnerPanel(Node):
    """
    The other player: their pseudo and their die (as on the map: their hp, empty once dead) on the
    first line, their four stats on the second, and their three dice on the third.

    The frame, the icons and the label of the dice never change; the rest are nodes over them,
    each redrawn alone when the other player plays. A pseudo too long for a small window is cut at
    the border of its label.

    Attributes:
        PADDING (int): The space inside the frame.
        DIE_SIZE (int): The size of the die of the player.
        DICE_SIZE (int): The size of their three dice.
        DICE_GAP (int): The space between two dice.
        STATS_TOP (int): Where the line of the stats is, from the top of the panel.
        DICE_TOP (int): Where the line of the dice is, from the top of the panel.
        name (Label): Their pseudo.
        die (Picture): Their die.
        stat_labels (list[Label]): The value of each stat.
        dice (list[Picture]): Their three dice.
    """

    PADDING = 12
    DIE_SIZE = 28
    DICE_SIZE = 32
    DICE_GAP = 10
    STATS_TOP = 38
    DICE_TOP = 76

    def __init__(
        self,
        theme: Theme,
        info: Readable[PartnerInfo | None],
        *,
        dice_title: str,
        height: int,
    ) -> None:
        """
        Create the panel.

        Args:
            theme (Theme): The graphic charter.
            info (Readable[PartnerInfo | None]): What the panel shows, followed from the view model
                (None: the panel is hidden).
            dice_title (str): The label before the dice.
            height (int): The height asked to the parent.
        """
        self.theme = theme
        self._icons = stat_icons()
        font_size = theme.GRID * 2
        self._line_height = theme.get_font(font_size).get_height()
        self._dice_title = theme.get_font(font_size).render(dice_title, True, theme.GRIS_TEXTE)
        partner = info.map(lambda shown: NOBODY if shown is None else shown)
        self.name = Label(
            theme,
            partner.map(lambda player: player.name),
            size=font_size,
            min_size=theme.GRID,
            color=theme.CUIVRE_TEXTE,
            align="left",
            antialias=True,
        )
        self.die = Picture(partner.map(lambda player: player.hp).map(self._die_of))
        # Drawn like the dice of the player (44 pixels), then reduced.
        faces = {
            value: pygame.transform.scale(die_picture(value, 44), (self.DICE_SIZE, self.DICE_SIZE)) for value in range(7)
        }

        def stat(index: int) -> Label:
            value = partner.map(lambda player: str(player.stats[index]))
            return Label(theme, value, size=font_size, color=theme.OS_CLAIR, align="left", antialias=True)

        def die(index: int) -> Picture:
            return Picture(partner.map(lambda player: faces[player.dice[index]]))

        self.stat_labels = [stat(index) for index in range(len(STAT_NAMES))]
        self.dice = [die(index) for index in range(3)]
        super().__init__(
            height=height,
            visible=info.map(lambda shown: shown is not None),
            children=[self.name, self.die, *self.stat_labels, *self.dice],
        )

    def _die_of(self, hp: int) -> Surface:
        """The die of the player, as on the map: the pips of their hp."""
        return pygame.transform.scale(EntitySurface.die_of(hp, self.theme.DE_PARTENAIRE), (self.DIE_SIZE, self.DIE_SIZE))

    @property
    def _column_width(self) -> int:
        """The width of a stat: the stats share the width of the panel."""
        return (self.rect.width - 2 * self.PADDING) // len(STAT_NAMES)

    def _stat_left(self, index: int) -> int:
        """Where the icon of a stat is."""
        return self.rect.left + self.PADDING + index * self._column_width

    def layout_children(self) -> None:
        """The pseudo and the die on the first line, a value beside each icon, the dice after their label."""
        rect, padding, line = self.rect, self.PADDING, self._line_height
        die_left = rect.right - padding - self.DIE_SIZE
        # 2 more pixels for an accent or a descender (É, g), which go past the font: the text stays at 8 pixels.
        self.name.arrange(Rect(rect.left + padding, rect.top + 7, die_left - padding - rect.left - padding, line + 2))
        self.die.arrange(Rect(die_left, rect.top + 8, self.DIE_SIZE, self.DIE_SIZE))
        value_offset = ICON_SIZE + 4
        for index, label in enumerate(self.stat_labels):
            top = rect.top + self.STATS_TOP + 2
            label.arrange(Rect(self._stat_left(index) + value_offset, top, self._column_width - value_offset, line))
        left = rect.left + padding + self._dice_title.get_width() + padding
        size = self.DICE_SIZE
        for index, die in enumerate(self.dice):
            die.arrange(Rect(left + index * (size + self.DICE_GAP), rect.top + self.DICE_TOP, size, size))

    def draw(self, surface: Surface) -> None:
        theme, rect, padding = self.theme, self.rect, self.PADDING
        PixelFrame(rect, theme, fill=theme.FER_NOIR, border=theme.CUIVRE, decorative_corners=False).draw(surface)
        for index, name in enumerate(STAT_NAMES):
            surface.blit(self._icons[name], (self._stat_left(index), rect.top + self.STATS_TOP))
        surface.blit(self._dice_title, (rect.left + padding, rect.top + self.DICE_TOP + 6))
