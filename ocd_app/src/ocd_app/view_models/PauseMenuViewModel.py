"""The content and the actions of the pause menu of the game, independent from pygame."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum
from typing import TYPE_CHECKING

from ocd_app.ui.Observable import Observable

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager


class PauseMenuMessage(Enum):
    """Semantic messages shown by the pause menu."""

    NONE = "none"
    SAVE_FAILED = "save_failed"


class PauseMenuViewModel:
    """
    The content of the popup opened by the settings button of the game, over the game screen.

    Attributes:
        navigation_manager (NavigationManager): The manager used to go back to the main menu.
        on_save (Callable[[], bool]): Saves the current game, True if it is saved.
        on_resume (Callable[[], object]): Closes the popup: the game goes on.
        on_exit (Callable[[], object]): Leaves the game (ends it for the other player in multiplayer).
        has_ended (Callable[[], bool]): Whether the other player has left the game meanwhile.
        on_ended (Callable[[], object]): Leaves the game cut by the other player (its crash copy is kept).
        message (Observable[PauseMenuMessage]): Why the game was not saved (the view shows it).
        tutorial_step (Observable[int | None]): The current rules tutorial step, or None when closed.

    Methods:
        resume(self) -> None:
            Close the popup, or go back to the main menu if the other player has left the game.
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
        on_resume: Callable[[], object],
        on_exit: Callable[[], object] = lambda: None,
        has_ended: Callable[[], bool] = lambda: False,
        on_ended: Callable[[], object] = lambda: None,
    ) -> None:
        """
        Create the content of the popup.

        Args:
            navigation_manager (NavigationManager): The manager used to go back to the main menu.
            on_save (Callable[[], bool]): Saves the current game, True if it is saved.
            on_resume (Callable[[], object]): Closes the popup: the game goes on.
            on_exit (Callable[[], object]): Leaves the game (ends it for the other player in multiplayer).
            has_ended (Callable[[], bool]): Whether the other player has left the game meanwhile.
            on_ended (Callable[[], object]): Leaves the game cut by the other player (its crash copy is kept).
        """
        self.navigation_manager = navigation_manager
        self.on_save = on_save
        self.message: Observable[PauseMenuMessage] = Observable(PauseMenuMessage.NONE)
        self.tutorial_step: Observable[int | None] = Observable(None)
        self.on_resume = on_resume
        self.on_exit = on_exit
        self.has_ended = has_ended
        self.on_ended = on_ended

    def resume(self) -> None:
        """Close the popup, or go back to the main menu if the other player has left the game."""
        if not self.leave_if_ended():
            self.on_resume()

    def start_tutorial(self) -> None:
        """Show the first rules tutorial step."""
        self.tutorial_step.value = 0

    def previous_tutorial_step(self) -> None:
        """Go to the previous rules tutorial step."""
        step = self.tutorial_step.value
        if step is not None and step > 0:
            self.tutorial_step.value = step - 1

    def next_tutorial_step(self, step_count: int) -> None:
        """Go forward, or close the tutorial after the last step."""
        step = self.tutorial_step.value
        if step is None:
            return
        if step >= step_count - 1:
            self.finish_tutorial()
        else:
            self.tutorial_step.value = step + 1

    def finish_tutorial(self) -> None:
        """Close the tutorial and return to the pause menu."""
        self.tutorial_step.value = None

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
            self.message.value = PauseMenuMessage.SAVE_FAILED
            return
        self.message.value = PauseMenuMessage.NONE
        self.exit()

    def exit(self) -> None:
        """Leave the game, then go back to the main menu without saving."""
        self.on_exit()
        self._go_home()

    def _go_home(self) -> None:
        # Imported here: the home screen leads back to the game, which opens this popup.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
