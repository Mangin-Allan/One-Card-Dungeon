"""Who is playing: the logged player and their partner in a party."""

from dataclasses import dataclass


@dataclass
class Session:
    """
    Who is logged in and with whom, kept by the shared auth service.

    Attributes:
        player (str | None): The pseudo of the logged player (player 1), None before the login.
        partner (str | None): The pseudo of the second player of the party (coop), or None.
        token (str | None): The short access token given by the API, sent with the requests.
        refresh_token (str | None): The long token that gives new tokens when the access token has expired.
        expired (bool): True once the session has ended (refresh token refused): the game goes back
            to the login screen.
        is_admin (bool): Whether the authenticated account has administrator privileges.
    """

    player: str | None = None
    partner: str | None = None
    token: str | None = None
    refresh_token: str | None = None
    expired: bool = False
    is_admin: bool = False
