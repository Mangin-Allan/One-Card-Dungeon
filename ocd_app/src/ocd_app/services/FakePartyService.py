from ocd_app.services.IPartyService import IPartyService


class FakePartyService(IPartyService):
    """Players kept in memory until the API exists. Every invite is accepted at once."""

    def __init__(self, players: list[str] | None = None) -> None:
        """
        Create the service.

        Args:
            players (list[str] | None): The known pseudos (a few test players if not given).
        """
        self._players = players if players is not None else ["testplayer", "alice", "bob", "carol", "dave"]

    def search(self, text: str, exclude: str | None) -> list[str]:
        """Find the known players whose pseudo contains the text."""
        return [player for player in self._players if text.lower() in player.lower() and player != exclude]

    def invite(self, sender: str, receiver: str) -> bool:
        """Accept every invite."""
        return True
