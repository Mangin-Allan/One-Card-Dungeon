"""Find other players and invite them in a party (coop). The real service will go through the API."""

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from ocd_app.services.PartyError import PartyError
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.shared.IAuthService import IAuthService


class IPartyService(ABC):
    """
    Find the players and send them party invites, through one shared instance.

    Methods:
        instance(cls) -> IPartyService:
            The shared service.
        search(self, text: str, exclude: str | None) -> list[str]:
            Find the players whose pseudo contains the text (case ignored), without exclude.
        invite(self, sender: str, receiver: str) -> bool:
            Invite a player; True when the request was sent.
    """

    _instance: ClassVar["IPartyService | None"] = None

    party: dict[str, Any]
    pending_invites: list[dict[str, Any]]
    game_ready_event: dict[str, Any] | None = None
    last_error: PartyError = PartyError.NONE
    last_error_message: str = ""
    invite_status: PartyStatus = PartyStatus.IDLE
    leave_status: str

    def __init__(self) -> None:
        """Create the service, which will be shared by all views."""
        self.party = {}
        self.pending_invites = []
        self.last_error = PartyError.NONE
        self.last_error_message = ""
        self.invite_status = PartyStatus.IDLE
        self.leave_status = "IDLE"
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

            pseudo = IAuthService.instance().session.player or "GUEST"
            IPartyService._instance = ApiPartyService(pseudo)
        return IPartyService._instance

    @classmethod
    def reset(cls) -> None:
        """
        Leave the lobby when the session ends: the next player who logs in gets a new service,
        with their own pseudo and tokens.
        """
        if IPartyService._instance is not None:
            IPartyService._instance.close()
            IPartyService._instance = None

    def close(self) -> None:
        """Leave the lobby (close the connection); nothing to close by default."""
        return

    @abstractmethod
    def invite(self, sender: str, receiver: str) -> bool:
        """
        Invite a player in a party.

        Args:
            sender (str): The pseudo of the player who invites.
            receiver (str): The pseudo of the invited player.

        Returns:
            bool: True when the invite request was sent.
        """

    def accept_invite(self, invite_id: str) -> None:
        """Accept an incoming party invite."""

    def decline_invite(self, invite_id: str) -> None:
        """Decline an incoming party invite."""

    def leave_party(self) -> bool:
        """Ask the lobby to dissolve the current group; return whether the request was sent."""
        return False

    def leave_party_and_wait(self) -> bool:
        """Ask the lobby to dissolve the group and wait for the server to process the request."""
        return self.leave_party()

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
