"""The panel of the player on the game screen: their stats, and the slots of the dice while they are assigned."""

from collections.abc import Callable

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.components.TextLayout import fit_text_font
from ocd_app.services.Themes import Theme
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from pygame.rect import Rect
from pygame.surface import Surface


class PlayerPanel:
    """
    The panel of a player without a skill on the screen: their pseudo above 4 stat cards
    (move, attack, defense, range). Each card shows the base stat, then the total of the turn,
    or the slot of a die while the dice are assigned. A character with a skill gets a subclass
    (see PlayerPanelFactory).

    Attributes:
        CARD_SLOTS (tuple[DiceSlot, ...]): The slot of each card, in the order of the cards.
        rect (Rect): The area of the panel.

    Methods:
        buttons (property) -> list[Button]:
            The buttons of the character (none here).
        slot_rects(self, slots: tuple[DiceSlot, ...]) -> dict[DiceSlot, Rect]:
            Where the given slots are, each on its own card.
        draw(self, surface, base_stats, total_stats, assignment, dragged_die) -> None:
            Draw the panel.
        draw_buttons(self, surface: Surface) -> None:
            Draw the buttons of the character.
    """

    CARD_SLOTS = (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE, DiceSlot.RANGE)

    def __init__(
        self,
        rect: Rect,
        theme: Theme,
        stat_icons: dict[str, Surface],
        render_die: Callable[[int], Surface],
        card_size: tuple[int, int],
        die_size: int,
    ) -> None:
        """
        Create the panel.

        Args:
            rect (Rect): The area of the panel.
            theme (Theme): The graphic charter.
            stat_icons (dict[str, Surface]): The icon of each stat, by name.
            render_die (Callable[[int], Surface]): Gives the image of a die from its value.
            card_size (tuple[int, int]): The width of a card and the gap between two cards.
            die_size (int): The side of a die.
        """
        self.rect = rect
        self.theme = theme
        self._stat_icons = stat_icons
        self._render_die = render_die
        self._card_width, self._card_gap = card_size
        self._die_size = die_size

    @property
    def buttons(self) -> list[Button]:
        """The buttons of the character: none for a player without a skill on the screen."""
        return []

    def _card_left(self, index: int) -> int:
        """The left of the card at the given index."""
        return self.rect.left + 8 + index * (self._card_width + self._card_gap)

    def slot_rects(self, slots: tuple[DiceSlot, ...]) -> dict[DiceSlot, Rect]:
        """
        Where the given slots are, each on its own card (a slot never moves to another card).

        Args:
            slots (tuple[DiceSlot, ...]): The slots shown.

        Returns:
            dict[DiceSlot, Rect]: The drop area of each slot.
        """
        card_bottom = self.rect.bottom - 8
        return {
            slot: Rect(
                self._card_left(self.CARD_SLOTS.index(slot)) + (self._card_width - self._die_size) // 2,
                card_bottom - self._die_size - 4,
                self._die_size,
                self._die_size,
            )
            for slot in slots
        }

    def draw(
        self,
        surface: Surface,
        base_stats: tuple[tuple[str, int, str], ...],
        total_stats: tuple[int, ...],
        assignment: DiceAssignmentViewModel | None,
        dragged_die: int | None,
        title: str = "PLAYER",
    ) -> None:
        """
        Draw the title and the 4 cards: the slots of the dice while they are assigned, the totals otherwise.

        Args:
            surface (Surface): Where the panel is drawn.
            base_stats (tuple[tuple[str, int, str], ...]): The (key, value, icon name) of each base stat.
            total_stats (tuple[int, ...]): The stats of the turn, in the order of the cards.
            assignment (DiceAssignmentViewModel | None): The dice being assigned, None outside the assignment.
            dragged_die (int | None): The die being dragged, drawn under the mouse instead of in its slot.
            title (str): Shown above the cards: the pseudo of the player.
        """
        pygame.draw.rect(surface, self.theme.FER_NOIR, self.rect)
        small_font = self.theme.get_font(self.theme.GRID * 2)
        stat_font = self.theme.get_font(self.theme.GRID * 3)

        title_font = fit_text_font(
            title,
            self.theme.get_font,
            self.rect.width - 16,
            self.theme.GRID * 2,
            self.theme.GRID,
        )
        title_surface = title_font.render(title, False, self.theme.CUIVRE_TEXTE)
        surface.blit(
            title_surface,
            title_surface.get_rect(midtop=(self.rect.centerx, self.rect.top + 8)),
        )

        shown_slots = assignment.available_slots if assignment is not None else ()
        slot_rects = self.slot_rects(shown_slots)
        cards_top = self.rect.top + 30
        card_height = self.rect.bottom - 8 - cards_top

        for index, (_, base_value, icon_name) in enumerate(base_stats):
            card_rect = Rect(self._card_left(index), cards_top, self._card_width, card_height)
            PixelFrame(
                card_rect, self.theme, fill=self.theme.CHARBON, border=self.theme.GRIS_BORD, decorative_corners=False
            ).draw(surface)
            icon = self._stat_icons[icon_name]
            surface.blit(icon, icon.get_rect(midtop=(card_rect.centerx, card_rect.top + 4)))
            base_surface = small_font.render(str(base_value), False, self.theme.GRIS_TEXTE)
            surface.blit(base_surface, base_surface.get_rect(midtop=(card_rect.centerx, card_rect.top + 32)))

            slot = self.CARD_SLOTS[index]
            if assignment is not None and slot in slot_rects:
                slot_rect = slot_rects[slot]
                pygame.draw.rect(surface, self.theme.GRIS_BORD, slot_rect, width=2, border_radius=4)
                assigned_die = assignment.die_in(slot)
                if assigned_die is not None and assigned_die != dragged_die:
                    surface.blit(self._render_die(assignment.dices[assigned_die]), slot_rect)
            else:
                total_surface = stat_font.render(str(total_stats[index]), False, self.theme.OS_CLAIR)
                surface.blit(total_surface, total_surface.get_rect(midbottom=(card_rect.centerx, card_rect.bottom - 6)))

    def draw_buttons(self, surface: Surface) -> None:
        """
        Draw the buttons of the character (none here).

        Args:
            surface (Surface): Where the buttons are drawn.
        """
        for button in self.buttons:
            button.draw(surface)
