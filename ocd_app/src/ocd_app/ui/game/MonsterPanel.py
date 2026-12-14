"""The top of the right column of the game screen: the level, the turn and the monster."""

from __future__ import annotations

import pygame
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Picture import Picture
from ocd_app.ui.game.GamePictures import STAT_NAMES, picture, stat_icons
from ocd_app.ui.game.StatCard import StatCard
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.game.model.MonsterInfo import MonsterInfo
from pygame.surface import Surface


class MonsterPanel(Node):
    """
    The level and the turn in the top left corner, the monster at the center, and its four stat
    cards under it (move, attack, defense, range). The gear of the pause menu is drawn over the
    top right corner by the view.

    Each part that changes is its own node: a new turn redraws only its line, a new level its line
    and the monster.

    Attributes:
        CARD_WIDTH (int): The width of a stat card.
        CARD_GAP (int): The space between two cards.
        CARDS_TOP (int): Where the cards start, from the top of the panel.
        MONSTER_SIZE (int): The size of the picture of the monster.
        INDICATOR_HEIGHT (int): The height of the line of the level, and of the turn.
        level_label, turn_label (Label): The level and the turn, each on its line, in a smaller
            font if the translation is long.
        monster (Picture): The picture of the monster.
        value_labels (list[Label]): The value of each stat, on its card.
    """

    CARD_WIDTH = 64
    CARD_GAP = 5
    CARDS_TOP = 58
    MONSTER_SIZE = 48
    INDICATOR_HEIGHT = 20

    def __init__(self, theme: Theme, info: Readable[MonsterInfo], *, height: int) -> None:
        """
        Create the panel.

        Args:
            theme (Theme): The graphic charter.
            info (Readable[MonsterInfo]): What the panel shows, followed from the view model.
            height (int): The height asked to the parent.
        """
        self.theme = theme
        text = InternationalisationService.getInstance().getValue
        level_text, turn_text = text("game_level_indicator"), text("game_turn_indicator")
        size = theme.GRID * 2

        def indicator(line: Readable[str]) -> Label:
            return Label(
                theme,
                line,
                size=size,
                min_size=theme.GRID,
                color=theme.CUIVRE_TEXTE,
                align="left",
                height=self.INDICATOR_HEIGHT,
            )

        self.level_label = indicator(info.map(lambda monster: level_text.format(number=monster.level + 1)))
        self.turn_label = indicator(info.map(lambda monster: turn_text.format(number=monster.turn)))
        name = info.map(lambda monster: monster.name)
        self.monster = Picture(
            name.map(lambda monster: picture(monster.lower(), (self.MONSTER_SIZE, self.MONSTER_SIZE))),
            width=self.MONSTER_SIZE,
            height=self.MONSTER_SIZE,
        )
        self.value_labels: list[Label] = []
        icons = stat_icons()
        cards = [self._card(index, icons[stat], info) for index, stat in enumerate(STAT_NAMES)]
        super().__init__(height=height, children=[
            # The lines on the left of the monster, as wide as the space on its right (under the gear).
            Align(Row(padding=Insets(8, 6, 8, 0), height=6 + self.MONSTER_SIZE, children=[
                Column(gap=2, children=[self.level_label, self.turn_label]),
                self.monster,
                Spacer(),
            ]), anchor="top"),
            Row(padding=Insets(8, self.CARDS_TOP, 8, 8), gap=self.CARD_GAP, children=cards),
        ])

    def _card(self, index: int, icon: Surface, info: Readable[MonsterInfo]) -> StatCard:
        """A card: the value of the stat at the bottom, under its icon."""
        theme = self.theme
        size = theme.GRID * 3
        value = Label(
            theme,
            info.map(lambda monster: str(monster.stats[index])),
            size=size,
            color=theme.OS_CLAIR,
            height=theme.get_font(size).get_height(),
        )
        self.value_labels.append(value)
        return StatCard(theme, icon, icon_top=6, width=self.CARD_WIDTH, children=[
            Align(value, anchor="bottom", margin=Insets(bottom=8)),
        ])

    def draw(self, surface: Surface) -> None:
        pygame.draw.rect(surface, self.theme.FER_NOIR, self.rect)
