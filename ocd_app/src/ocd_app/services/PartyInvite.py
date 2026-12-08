"""An invite to join the party of another player."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PartyInvite:
    """
    An invite to join the party of another player, received from the lobby.

    Attributes:
        invite_id (str): The id of the invite, to answer it.
        sender (str): The pseudo of the player who invites.
    """

    invite_id: str
    sender: str
