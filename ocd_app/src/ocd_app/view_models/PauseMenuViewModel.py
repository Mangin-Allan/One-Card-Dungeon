"""The content and the actions of the pause menu, independent from pygame."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ocd_app.view_models.ButtonModel import ButtonModel

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory


class PauseMenuViewModel:
    """
    The content of the popup opened by the settings button of the game.

    Attributes:
        navigation_manager (NavigationManager): The manager used to change view.
        on_save (Callable[[], object]): Saves the current game.
        resume_view (ViewFactory): Builds the game view to go back to.

    Methods:
        buttons(self) -> list[ButtonModel]:
            The buttons of the popup, the first one is the primary action.
        resume(self) -> None:
            Go back to the game.
        save_and_exit(self) -> None:
            Save the game, then go back to the main menu.
        exit(self) -> None:
            Go back to the main menu without saving.
    """

    def __init__(
        self,
        navigation_manager: NavigationManager,
        on_save: Callable[[], object],
        resume_view: ViewFactory,
    ) -> None:
        """
        Create the content of the popup.

        Args:
            navigation_manager (NavigationManager): The manager used to change view.
            on_save (Callable[[], object]): Saves the current game.
            resume_view (ViewFactory): Builds the game view to go back to.
        """
        self.navigation_manager = navigation_manager
        self.on_save = on_save
        self.resume_view = resume_view

    @property
    def buttons(self) -> list[ButtonModel]:
        """The buttons of the popup, the first one is the primary action."""
        return [
            ButtonModel("resume", "Resume", True),
            ButtonModel("save_and_exit", "Save and exit", False),
            ButtonModel("exit", "Exit", False),
        ]

    def resume(self) -> None:
        """Go back to the game."""
        self.navigation_manager.goto(self.resume_view)

    def save_and_exit(self) -> None:
        """Save the game, then go back to the main menu."""
        self.on_save()
        self.exit()

    def exit(self) -> None:
        """Go back to the main menu without saving."""
        # Imported here: the home screen leads back to the game, which opens this popup.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
