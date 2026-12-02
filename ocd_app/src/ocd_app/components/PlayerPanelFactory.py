"""Choose the panel of the player of the game screen from their view model."""

from collections.abc import Callable

from ocd_app.components.PlayerPanel import PlayerPanel
from ocd_app.components.RerollPlayerPanel import RerollPlayerPanel
from ocd_app.services.Themes import Theme
from ocd_app.view_models.PlayerViewModel import PlayerViewModel
from pygame.rect import Rect
from pygame.surface import Surface


class PlayerPanelFactory:
    """
    Create the panel matching the player: with the Skill button if the skill rolls the dice again.

    Methods:
        create(...) -> PlayerPanel:
            The panel of the player.
    """

    @staticmethod
    def create(
        player: PlayerViewModel,
        rect: Rect,
        theme: Theme,
        stat_icons: dict[str, Surface],
        render_die: Callable[[int], Surface],
        card_size: tuple[int, int],
        die_size: int,
        skill_button_rect: Rect,
        on_skill: Callable[[], None],
    ) -> PlayerPanel:
        """
        Create the panel of the player.

        Args:
            player (PlayerViewModel): The view model of the player, which tells their skill.
            rect (Rect): The area of the stat cards.
            theme (Theme): The graphic charter.
            stat_icons (dict[str, Surface]): The icon of each stat, by name.
            render_die (Callable[[int], Surface]): Gives the image of a die from its value.
            card_size (tuple[int, int]): The width of a card and the gap between two cards.
            die_size (int): The side of a die.
            skill_button_rect (Rect): Where the Skill button is, if the player has one.
            on_skill (Callable[[], None]): Called by a click on the Skill button.

        Returns:
            PlayerPanel: A RerollPlayerPanel if the skill rolls the dice again, a PlayerPanel otherwise.
        """
        if player.has_reroll_skill:
            return RerollPlayerPanel(
                rect, theme, stat_icons, render_die, card_size, die_size, skill_button_rect, on_skill
            )
        return PlayerPanel(rect, theme, stat_icons, render_die, card_size, die_size)
