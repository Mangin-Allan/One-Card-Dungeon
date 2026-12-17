"""The panel of the player on the game screen: their stats, and the slots of the dice while they are assigned."""

from __future__ import annotations

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.game.GamePictures import STAT_NAMES, stat_icons
from ocd_app.ui.game.StatCard import StatCard
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node, Prop
from ocd_app.ui.Observable import Readable
from ocd_app.ui.Row import Row
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.game.model.PlayerInfo import PlayerInfo
from pygame.rect import Rect
from pygame.surface import Surface


class DieSlotNode(Node):
    """The outline of a slot, where a die is dropped while the dice are assigned."""

    def __init__(self, theme: Theme, *, size: int, visible: Prop[bool]) -> None:
        """
        Create a slot.

        Args:
            theme (Theme): The graphic charter.
            size (int): The size of a die.
            visible (Prop[bool]): Whether the slot is shown, followed from the view model.
        """
        self.theme = theme
        super().__init__(width=size, height=size, visible=visible)

    def draw(self, surface: Surface) -> None:
        pygame.draw.rect(surface, self.theme.GRIS_BORD, self.rect, width=2, border_radius=4)


class PlayerPanel(Node):
    """
    The pseudo of the player above four stat cards (move, attack, defense, range). Each card shows
    the base stat, then the total of the turn, or the slot of a die while the dice are assigned
    (the range only with the skill of the ranger). The dice themselves are drawn by DiceLayer.

    Each part that changes is its own node: a stat, a total or a slot that changes redraws only
    itself, not the panel.

    Attributes:
        CARD_SLOTS (tuple[DiceSlot, ...]): The slot of each card, in the order of the cards.
        CARD_WIDTH (int): The width of a card.
        CARD_GAP (int): The space between two cards.
        CARDS_TOP (int): Where the cards start, from the top of the panel.
        name (Label): The pseudo of the player.
        cards (list[StatCard]): The cards, in the order of CARD_SLOTS.
        base_labels, total_labels (list[Label]): The base stat and the total of the turn, on each card.

    Methods:
        slot_rect(self, slot: DiceSlot) -> Rect:
            Where a slot is, on its card.
        slot_rects(self) -> dict[DiceSlot, Rect]:
            Where the slots shown are.
        slot_at(self, position: tuple[int, int]) -> DiceSlot | None:
            The slot shown under a position.
    """

    CARD_SLOTS = (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE, DiceSlot.RANGE)
    CARD_WIDTH = 64
    CARD_GAP = 5
    CARDS_TOP = 30

    def __init__(
        self,
        theme: Theme,
        info: Readable[PlayerInfo],
        slots: Readable[tuple[DiceSlot, ...]],
        *,
        default_name: str,
        die_size: int,
        height: int,
    ) -> None:
        """
        Create the panel.

        Args:
            theme (Theme): The graphic charter.
            info (Readable[PlayerInfo]): The pseudo and the stats, followed from the view model.
            slots (Readable[tuple[DiceSlot, ...]]): The slots shown while the dice are assigned (none otherwise).
            default_name (str): Shown when the pseudo is unknown.
            die_size (int): The size of a die, and of its slot.
            height (int): The height asked to the parent.
        """
        self.theme = theme
        self.die_size = die_size
        small = theme.GRID * 2
        self.name = Label(
            theme,
            info.map(lambda player: player.name or default_name),
            size=small,
            min_size=theme.GRID,
            color=theme.CUIVRE_TEXTE,
            height=theme.get_font(small).get_height() + 2,  # an accent or a descender (É, g) goes past the font
        )
        self.base_labels: list[Label] = []
        self.total_labels: list[Label] = []
        self._slots: dict[DiceSlot, DieSlotNode] = {}
        icons = stat_icons()
        self.cards = [self._card(index, icons[name], info, slots) for index, name in enumerate(STAT_NAMES)]
        super().__init__(height=height, children=[
            Align(self.name, anchor="top", margin=Insets(8, 7, 8, 0)),  # the text at 8 pixels from the top
            Row(padding=Insets(8, self.CARDS_TOP, 8, 8), gap=self.CARD_GAP, children=self.cards),
        ])

    def _card(
        self, index: int, icon: Surface, info: Readable[PlayerInfo], slots: Readable[tuple[DiceSlot, ...]]
    ) -> StatCard:
        """A card: the base stat under the icon, and at the bottom the total of the turn, or the slot of a die."""
        theme = self.theme
        small, large = theme.GRID * 2, theme.GRID * 3
        slot = self.CARD_SLOTS[index]
        slot_shown = slots.map(lambda shown: slot in shown)
        base = Label(
            theme,
            info.map(lambda player: str(player.base_stats[index])),
            size=small,
            color=theme.GRIS_TEXTE,
            height=theme.get_font(small).get_height(),
        )
        total = Label(
            theme,
            info.map(lambda player: str(player.total_stats[index])),
            size=large,
            color=theme.OS_CLAIR,
            height=theme.get_font(large).get_height(),
            visible=slot_shown.map(lambda shown: not shown),
        )
        self.base_labels.append(base)
        self.total_labels.append(total)
        self._slots[slot] = DieSlotNode(theme, size=self.die_size, visible=slot_shown)
        return StatCard(theme, icon, icon_top=4, width=self.CARD_WIDTH, children=[
            Align(base, anchor="top", margin=Insets(top=32)),
            Align(total, anchor="bottom", margin=Insets(bottom=6)),
            Align(self._slots[slot], anchor="bottom", margin=Insets(bottom=4)),
        ])

    def slot_rect(self, slot: DiceSlot) -> Rect:
        """
        Where a slot is: at the bottom of its card (a slot never moves to another card).

        Args:
            slot (DiceSlot): The slot.

        Returns:
            Rect: The drop area of the slot, of the size of a die.
        """
        return Rect(self._slots[slot].rect)

    def slot_rects(self) -> dict[DiceSlot, Rect]:
        """
        Where the slots shown are.

        Returns:
            dict[DiceSlot, Rect]: The drop area of each slot shown (none outside the assignment).
        """
        return {slot: Rect(node.rect) for slot, node in self._slots.items() if node.visible}

    def slot_at(self, position: tuple[int, int]) -> DiceSlot | None:
        """
        The slot shown under a position.

        Args:
            position (tuple[int, int]): The position, in screen pixels.

        Returns:
            DiceSlot | None: The slot, None if there is none there.
        """
        return next((slot for slot, rect in self.slot_rects().items() if rect.collidepoint(position)), None)

    def draw(self, surface: Surface) -> None:
        pygame.draw.rect(surface, self.theme.FER_NOIR, self.rect)
