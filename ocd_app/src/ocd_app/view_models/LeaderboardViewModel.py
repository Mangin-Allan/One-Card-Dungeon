"""The state of the leaderboard screen, without pygame."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ocd_app.ui.Observable import Observable

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager


class LeaderboardViewModel:
    """
    The state of the leaderboard screen.

    There is no database yet: the leaderboard is always empty. The scores will be
    read here once they are stored, the view only shows what this class gives.

    Attributes:
        navigation_manager (NavigationManager | None): Used to leave the screen (None in some tests).
        entries (Observable[tuple[str, ...]]): The rows of the leaderboard, best score first. Empty for now.

    Methods:
        back(self) -> None:
            Go back to the main menu.
    """

    def __init__(self, navigation_manager: NavigationManager | None = None) -> None:
        """
        Create the state of the screen, with no score.

        Args:
            navigation_manager (NavigationManager | None): Used to leave the screen.
        """
        self.navigation_manager = navigation_manager
        self.entries: Observable[tuple[str, ...]] = Observable(())

    def back(self) -> None:
        """Go back to the main menu."""
        if self.navigation_manager is None:
            return
        # Imported here: the main menu opens this screen.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
