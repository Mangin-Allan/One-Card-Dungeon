"""Who is playing: the logged player and their partner in a party."""

from dataclasses import dataclass


@dataclass
class Session:
    """
    Who is logged in and with whom, kept by the shared auth service.

    Attributes:
        player (str | None): The pseudo of the logged player (player 1), None before the login.
        partner (str | None): The pseudo of the second player of the party (coop), or None.
        token (str | None): The access token given by the API at the login, sent with the requests.
    """

    player: str | None = None
    partner: str | None = None
    token: str | None = None
