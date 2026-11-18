from dataclasses import dataclass


@dataclass
class Session:
    """
    Who is logged in, kept by the shared auth service.

    Attributes:
        player (str | None): The pseudo of the logged player, None when playing without an account.
    """

    player: str | None = None
