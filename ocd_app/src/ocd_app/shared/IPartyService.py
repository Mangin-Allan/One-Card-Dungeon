"""Find other players and invite them in a party (coop). The real service will go through the API."""

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from ocd_app.services.LeaveError import LeaveError
from ocd_app.services.PartyError import PartyError
from ocd_app.services.PartyInvite import PartyInvite
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.ui.Observable import Observable


class IPartyService(ABC):
    """
    Find the players and send them party invites, through one shared instance.

    The state of the lobby is kept in observables, changed on the thread of the game loop only
    (a service that receives messages in another thread gives them to ``MainThreadExecutor``).
    A view model follows them with ``Tasks.watch`` or derives its values from them.

    Attributes:
        party_state (Observable[dict[str, Any]]): The party, as the game server describes it.
        invites (Observable[tuple[PartyInvite, ...]]): The invites received and not answered yet.
        game_ready (Observable[dict[str, Any] | None]): The game the game server opened for the
            party, until a screen joins it (and sets it back to None).
        invite_state (Observable[PartyStatus]): Where the last invite sent is.
        leave_state (Observable[str]): Where the last request to leave the party is (IDLE,
            PENDING, DONE, ERROR).
        connected (Observable[bool]): Whether the lobby can be reached.
        last_error (PartyError): Why the last invite failed (set before invite_state changes).
        last_error_message (str): Why the last request failed, in words, for the logs (set before
            the state changes).
        last_leave_error (LeaveError): Why the last request to leave the party failed (set before
            leave_state changes).
        party, game_ready_event, invite_status, leave_status: Shortcuts to read and set the
            value of the observables above, for the code that reads the lobby when it needs it.

    Methods:
        instance(cls) -> IPartyService:
            The shared service.
        search(self, text: str, exclude: str | None) -> list[str]:
            Find the players whose pseudo contains the text (case ignored), without exclude.
        invite(self, sender: str, receiver: str) -> bool:
            Invite a player; True when the request was sent.
    """

    _instance: ClassVar["IPartyService | None"] = None

    def __init__(self) -> None:
        """Create the service, which will be shared by all views."""
        self.party_state: Observable[dict[str, Any]] = Observable({})
        self.invites: Observable[tuple[PartyInvite, ...]] = Observable(())
        self.game_ready: Observable[dict[str, Any] | None] = Observable(None)
        self.invite_state: Observable[PartyStatus] = Observable(PartyStatus.IDLE)
        self.leave_state: Observable[str] = Observable("IDLE")
        self.connected: Observable[bool] = Observable(True)
        self.last_error: PartyError = PartyError.NONE
        self.last_error_message: str = ""
        self.last_leave_error: LeaveError = LeaveError.NONE
        super().__init__()

    # --- shortcuts to the values of the observables ---------------------------------------

    @property
    def party(self) -> dict[str, Any]:
        """The party, as the game server describes it (setting it tells the observers)."""
        return self.party_state.value

    @party.setter
    def party(self, party: dict[str, Any]) -> None:
        self.party_state.value = party

    @property
    def game_ready_event(self) -> dict[str, Any] | None:
        """The game opened for the party, until a screen joins it (setting it tells the observers)."""
        return self.game_ready.value

    @game_ready_event.setter
    def game_ready_event(self, event: dict[str, Any] | None) -> None:
        self.game_ready.value = event

    @property
    def invite_status(self) -> PartyStatus:
        """Where the last invite sent is (setting it tells the observers)."""
        return self.invite_state.value

    @invite_status.setter
    def invite_status(self, status: PartyStatus) -> None:
        self.invite_state.value = status

    @property
    def leave_status(self) -> str:
        """Where the last request to leave the party is (setting it tells the observers)."""
        return self.leave_state.value

    @leave_status.setter
    def leave_status(self, status: str) -> None:
        self.leave_state.value = status

    def receive_invite(self, invite: PartyInvite) -> None:
        """
        Keep an invite received until it is answered.

        Args:
            invite (PartyInvite): The invite.
        """
        self.invites.value = (*self.invites.value, invite)

    def _forget_invite(self, invite_id: str) -> None:
        self.invites.value = tuple(invite for invite in self.invites.value if invite.invite_id != invite_id)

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
        """Accept an incoming party invite: it is no longer waiting for an answer."""
        self._forget_invite(invite_id)

    def decline_invite(self, invite_id: str) -> None:
        """Decline an incoming party invite: it is no longer waiting for an answer."""
        self._forget_invite(invite_id)

    def cancel_invite(self) -> None:
        """Stop waiting for the answer to the last invite sent: it is forgotten."""
        if self.invite_status is PartyStatus.PENDING:
            self.invite_status = PartyStatus.IDLE

    def leave_party(self) -> bool:
        """Ask the lobby to dissolve the current group; return whether the request was sent."""
        return False

    def give_up_leave(self) -> None:
        """Stop waiting for the party to be split: the lobby did not answer in time."""
        if self.leave_status == "PENDING":
            self.last_leave_error = LeaveError.CONNECTION_LOST
            self.leave_status = "ERROR"

    def leave_party_and_wait(self) -> bool:
        """
        Ask the lobby to dissolve the group and wait until the server got the request (it blocks:
        run it with ``Tasks.run``). It changes nothing of the state, so it can run in any thread.

        Returns:
            bool: Whether the server got the request.
        """
        return False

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
