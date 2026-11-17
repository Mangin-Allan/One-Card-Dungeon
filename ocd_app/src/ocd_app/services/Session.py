"""The player logged in the game, shared by the views through the navigation manager."""


class Session:
    """
    Who is logged in. No player means the game is played without an account.

    Attributes:
        player (str | None): The pseudo of the logged player, or None.

    Methods:
        login(self, pseudo: str) -> None:
            Remember the logged player.
        logout(self) -> None:
            Forget the logged player.
    """

    def __init__(self) -> None:
        """Create a session without player."""
        self.player: str | None = None

    def login(self, pseudo: str) -> None:
        """
        Remember the logged player.

        Args:
            pseudo (str): The pseudo of the player.
        """
        self.player = pseudo

    def logout(self) -> None:
        """Forget the logged player."""
        self.player = None
