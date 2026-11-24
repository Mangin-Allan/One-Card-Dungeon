"""Find other players and invite them in a party (coop). The real service will go through the API."""

from abc import ABC, abstractmethod
from typing import Any, ClassVar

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

    party: dict[str, Any]
    pending_invites: list[dict[str, Any]]
    game_ready_event: dict[str, Any] | None = None
    last_error: str = ""
    invite_status: str = "IDLE"

    def __init__(self) -> None:
        """Create the service, which will be shared by all views."""
        self.party = {}
        self.pending_invites = []
        super().__init__()

    @classmethod
    def instance(cls) -> "IPartyService":
        """
        Get the shared service, created on the first call.

        Returns:
            IPartyService: The shared service.
        """
        if IPartyService._instance is None:
            from ocd_app.services.ApiPartyService import ApiPartyService

            session = IAuthService.instance().session
            pseudo = session.player or "GUEST"
            token = session.token or ""
            IPartyService._instance = ApiPartyService(pseudo, token=token)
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

    def accept_invite(self, invite_id: str) -> None:
        """Accept an incoming party invite."""

    def decline_invite(self, invite_id: str) -> None:
        """Decline an incoming party invite."""

    def select_class(self, player_class: str) -> None:
        """Select a character class in collaborative lobby."""

    def set_difficulty(
        self, difficulty: str, custom_map_data: dict[str, Any] | None = None
    ) -> None:
        """Set difficulty for the party."""

    def set_launch_mode(
        self,
        mode: str,
        save_id: str | None = None,
        save_data: dict[str, Any] | None = None,
    ) -> None:
        """Set launch mode for the party."""

    def launch_game(self) -> dict[str, Any]:
        """Launch the multiplayer game session."""
        return {}

