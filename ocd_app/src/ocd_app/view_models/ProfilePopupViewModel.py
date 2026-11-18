"""State of the profile popup of the home screen: search a player and invite them in a party."""

from ocd_app.services.IAuthService import IAuthService
from ocd_app.services.IPartyService import IPartyService
from ocd_app.services.Session import Session


class ProfilePopupViewModel:
    """
    The search bar and the players it finds.

    Attributes:
        MAX_RESULTS (int): The number of results that fit in the popup.
        party_service (IPartyService): Where the players are searched and invited.
        session (Session): Given the partner when the party is created.
        query (str): The typed search.
        results (tuple[str, ...]): The players found.

    Methods:
        type_text(self, text: str) -> bool:
            Add text to the search.
        erase(self) -> bool:
            Remove the last character of the search.
        invite(self, index: int) -> bool:
            Invite one of the results in the party.
    """

    MAX_RESULTS: int = 4

    def __init__(self, party_service: IPartyService | None = None, session: Session | None = None) -> None:
        """
        Create the popup with an empty search (every other player is listed).

        Args:
            party_service (IPartyService | None): Where the players are searched and invited (the shared service if not given).
            session (Session | None): The logged player (the session of the shared auth service if not given).
        """
        self.party_service = IPartyService.instance() if party_service is None else party_service
        self.session = IAuthService.instance().session if session is None else session
        self.query = ""
        self.results: tuple[str, ...] = ()
        self._search()

    def type_text(self, text: str) -> bool:
        """
        Add text to the search, without control characters, and search again.

        Args:
            text (str): The typed text.

        Returns:
            bool: True if the search changed.
        """
        added = "".join(char for char in text if char.isprintable())
        self.query += added
        self._search()
        return added != ""

    def erase(self) -> bool:
        """Remove the last character of the search, and search again. Returns True if one was removed."""
        if not self.query:
            return False
        self.query = self.query[:-1]
        self._search()
        return True

    def invite(self, index: int) -> bool:
        """
        Invite one of the results. The party is created when they accept.

        Args:
            index (int): The index of the player in results.

        Returns:
            bool: True when the party is created.
        """
        if not 0 <= index < len(self.results):
            return False
        receiver = self.results[index]
        if not self.party_service.invite(self.session.player or "GUEST", receiver):
            return False
        self.session.partner = receiver
        return True

    def _search(self) -> None:
        """Search the players matching the query, without the logged player."""
        found = self.party_service.search(self.query, exclude=self.session.player)
        self.results = tuple(found[: self.MAX_RESULTS])
