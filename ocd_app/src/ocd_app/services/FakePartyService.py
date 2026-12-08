"""Players kept in memory, to search and invite them until the API exists."""

from ocd_app.shared.IPartyService import IPartyService


class FakePartyService(IPartyService):
    """
    Players kept in memory until the API exists. Every invite is accepted at once.

    Methods:
        search(self, text: str, exclude: str | None) -> list[str]:
            Find the known players whose pseudo contains the text (case ignored), without exclude.
        invite(self, sender: str, receiver: str) -> bool:
            Accept every invite.
    """

    def __init__(self, players: list[str] | None = None) -> None:
        """
        Create the service.

        Args:
            players (list[str] | None): The known pseudos (a few test players if not given).
        """
        super().__init__()
        self._players = players if players is not None else ["testplayer", "alice", "bob", "carol", "dave"]

    def search(self, text: str, exclude: str | None) -> list[str]:
        """
        Find the known players whose pseudo contains the text (case ignored).

        Args:
            text (str): The text searched in the pseudos, empty to list every player.
            exclude (str | None): A pseudo left out of the results (the player who searches), or None.

        Returns:
            list[str]: The pseudos found, in the order of the known players.
        """
        return [player for player in self._players if text.lower() in player.lower() and player != exclude]

    def invite(self, sender: str, receiver: str) -> bool:
        """
        Accept every invite.

        Args:
            sender (str): The pseudo of the player who invites.
            receiver (str): The pseudo of the invited player.

        Returns:
            bool: Always True.
        """
        return True
