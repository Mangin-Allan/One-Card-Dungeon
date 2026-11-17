"""Find other players and invite them in a party (coop). The real service will go through the API."""

from abc import ABC, abstractmethod
from typing import ClassVar


class IPartyService(ABC):
    """
    Find the players and send them party invites, through one shared instance.

    Methods:
        instance(cls) -> IPartyService:
            The shared service.
        search(self, text: str, exclude: str | None) -> list[str]:
            Find the players whose pseudo contains the text (case ignored), without exclude.
        invite(self, sender: str, receiver: str) -> bool:
            Invite a player; True when he accepts and the party is created.
    """

    _instance: ClassVar["IPartyService | None"] = None

    @classmethod
    def instance(cls) -> "IPartyService":
        """
        Get the shared service, created on the first call.

        Returns:
            IPartyService: The shared service.
        """
        if IPartyService._instance is None:
            # the fake service until the API exists
            from ocd_app.services.FakePartyService import FakePartyService

            IPartyService._instance = FakePartyService()
        return IPartyService._instance

    @abstractmethod
    def search(self, text: str, exclude: str | None) -> list[str]:
        """Find the players whose pseudo contains the text (case ignored), without exclude."""

    @abstractmethod
    def invite(self, sender: str, receiver: str) -> bool:
        """Invite a player; True when he accepts and the party is created."""
