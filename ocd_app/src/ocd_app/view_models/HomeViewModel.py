"""State and menu actions of the Home screen, independent from pygame."""

from enum import Enum


class HomeAction(Enum):
    """Actions requested by the home menu."""

    NONE = "none"
    QUIT = "quit"


class HomeViewModel:
    """Own the home menu state without depending on pygame."""

    MENU_ITEMS = ("NEW GAME", "LOAD GAME", "LEADERBOARD", "SETTING", "QUIT")

    def __init__(self) -> None:
        self.hovered_button = -1
        self.profile_hovered = False
        self.message = ""

    def update_hover(self, button_index: int, profile_hovered: bool) -> None:
        """Store the element currently under the mouse cursor."""
        self.hovered_button = button_index
        self.profile_hovered = profile_hovered

    def activate_profile(self) -> None:
        """Show the profile placeholder message."""
        self.message = "PROFILE - COMING SOON"

    def activate_button(self, index: int) -> HomeAction:
        """Activate a menu item and return the action requiring application handling."""
        if not 0 <= index < len(self.MENU_ITEMS):
            return HomeAction.NONE
        label = self.MENU_ITEMS[index]
        if label == "QUIT":
            return HomeAction.QUIT
        self.message = f"{label} - COMING SOON"
        return HomeAction.NONE