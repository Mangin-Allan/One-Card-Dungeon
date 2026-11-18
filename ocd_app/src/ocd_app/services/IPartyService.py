"""Find other players and invite them in a party (coop). The real service will go through the API."""

from abc import ABC, abstractmethod
from typing import ClassVar

from ocd_app.services.IAuthService import IAuthService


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
            from ocd_app.services.ApiPartyService import ApiPartyService

            pseudo = IAuthService.instance().session.player or "GUEST"
            IPartyService._instance = ApiPartyService(pseudo)
        return IPartyService._instance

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
