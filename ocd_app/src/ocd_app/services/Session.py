from dataclasses import dataclass


@dataclass
class Session:
    """
    Who is logged in, shared by the views through the navigation manager.

    Attributes:
        player (str | None): The pseudo of the logged player, None when playing without an account.
    """

    player: str | None = None
