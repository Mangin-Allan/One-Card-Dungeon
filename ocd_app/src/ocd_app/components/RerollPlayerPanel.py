"""The panel of a player whose skill rolls the dice again: the player panel and the Skill button."""

from collections.abc import Callable

from ocd_app.components.Button import Button
from ocd_app.components.PlayerPanel import PlayerPanel
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from pygame.rect import Rect
from pygame.surface import Surface


class RerollPlayerPanel(PlayerPanel):
    """
    The panel of a player whose skill rolls the dice again (the witch, the barbarian):
    the stat cards, and the Skill button next to the dice.

    Attributes:
        rect (Rect): The area of the stat cards.
        skill_button (Button): Rolls the dice again with the skill.

    Methods:
        buttons (property) -> list[Button]:
            The Skill button.
    """

    def __init__(
        self,
        rect: Rect,
        theme: Theme,
        stat_icons: dict[str, Surface],
        render_die: Callable[[int], Surface],
        card_size: tuple[int, int],
        die_size: int,
        skill_button_rect: Rect,
        on_skill: Callable[[], None],
    ) -> None:
        """
        Create the panel and its Skill button.

        Args:
            rect (Rect): The area of the stat cards.
            theme (Theme): The graphic charter.
            stat_icons (dict[str, Surface]): The icon of each stat, by name.
            render_die (Callable[[int], Surface]): Gives the image of a die from its value.
            card_size (tuple[int, int]): The width of a card and the gap between two cards.
            die_size (int): The side of a die.
            skill_button_rect (Rect): Where the Skill button is.
            on_skill (Callable[[], None]): Called by a click on the Skill button.
        """
        super().__init__(rect, theme, stat_icons, render_die, card_size, die_size)
        self.i18n = InternationalisationService.getInstance()
        self.skill_button = Button(
            skill_button_rect, theme, self.i18n.getValue("game_skill"), on_skill
        )

    @property
    def buttons(self) -> list[Button]:
        """The Skill button."""
        return [self.skill_button]
