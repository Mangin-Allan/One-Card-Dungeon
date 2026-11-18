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
            Invite a player; True when they accept and the party is created.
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
        """
        Find the players whose pseudo contains the text (case ignored).

        Args:
            text (str): The text searched in the pseudos, empty to list every player.
            exclude (str | None): A pseudo left out of the results (the player who searches), or None.

        Returns:
            list[str]: The pseudos found.
        """

    @abstractmethod
    def invite(self, sender: str, receiver: str) -> bool:
        """
        Invite a player in a party.

        Args:
            sender (str): The pseudo of the player who invites.
            receiver (str): The pseudo of the invited player.

        Returns:
            bool: True when the invited player accepts and the party is created.
        """
