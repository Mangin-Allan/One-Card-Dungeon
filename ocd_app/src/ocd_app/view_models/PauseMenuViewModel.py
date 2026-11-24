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
        on_save (Callable[[], bool]): Saves the current game, True if it is saved.
        resume_view (ViewFactory): Builds the game view to go back to.
        on_exit (Callable[[], object]): Leaves the game (ends it for the other player in multiplayer).
        has_ended (Callable[[], bool]): Whether the other player has left the game meanwhile.
        on_ended (Callable[[], object]): Leaves the game cut by the other player (its crash copy is kept).
        message (str): Why the game was not saved, empty if nothing went wrong.

    Methods:
        buttons(self) -> list[ButtonModel]:
            The buttons of the popup, the first one is the primary action.
        resume(self) -> None:
            Go back to the game, or to the main menu if the other player has left it.
        leave_if_ended(self) -> bool:
            Go back to the main menu if the other player has left the game meanwhile.
        save_and_exit(self) -> None:
            Save the game, then go back to the main menu; stay in the popup if it can't be saved.
        exit(self) -> None:
            Go back to the main menu without saving.
    """

    def __init__(
        self,
        navigation_manager: NavigationManager,
        on_save: Callable[[], bool],
        resume_view: ViewFactory,
        on_exit: Callable[[], object] = lambda: None,
        has_ended: Callable[[], bool] = lambda: False,
        on_ended: Callable[[], object] = lambda: None,
    ) -> None:
        """
        Create the content of the popup.

        Args:
            navigation_manager (NavigationManager): The manager used to change view.
            on_save (Callable[[], bool]): Saves the current game, True if it is saved.
            resume_view (ViewFactory): Builds the game view to go back to.
            on_exit (Callable[[], object]): Leaves the game (ends it for the other player in multiplayer).
            has_ended (Callable[[], bool]): Whether the other player has left the game meanwhile.
            on_ended (Callable[[], object]): Leaves the game cut by the other player (its crash copy is kept).
        """
        self.navigation_manager = navigation_manager
        self.on_save = on_save
        self.message = ""
        self.resume_view = resume_view
        self.on_exit = on_exit
        self.has_ended = has_ended
        self.on_ended = on_ended

    @property
    def buttons(self) -> list[ButtonModel]:
        """The buttons of the popup, the first one is the primary action."""
        return [
            ButtonModel("resume", "Resume", True),
            ButtonModel("save_and_exit", "Save and exit", False),
            ButtonModel("exit", "Exit", False),
        ]

    def resume(self) -> None:
        """Go back to the game, or to the main menu if the other player has left it."""
        if not self.leave_if_ended():
            self.navigation_manager.goto(self.resume_view)

    def leave_if_ended(self) -> bool:
        """
        Go back to the main menu if the other player has left the game meanwhile.

        Returns:
            bool: True if the game is over and the main menu is opened.
        """
        if not self.has_ended():
            return False
        self.on_ended()
        self._go_home()
        return True

    def save_and_exit(self) -> None:
        """
        Save the game, then go back to the main menu.

        If the game can't be saved (API unreachable, session expired...), the popup stays open
        with a message: leaving would lose the game, and end it for the partner in multiplayer.
        """
        if not self.on_save():
            self.message = "SAVE FAILED, TRY AGAIN"
            return
        self.message = ""
        self.exit()

    def exit(self) -> None:
        """Leave the game, then go back to the main menu without saving."""
        self.on_exit()
        self._go_home()

    def _go_home(self) -> None:
        # Imported here: the home screen leads back to the game, which opens this popup.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
