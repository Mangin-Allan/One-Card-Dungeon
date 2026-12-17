"""State of the profile popup of the home screen: invite a player by exact pseudo, or leave the party."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum
from typing import ClassVar

from ocd_app.services.LeaveError import LeaveError
from ocd_app.services.PartyError import PartyError
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Observable import Observable


class InviteMessages(Enum):
    """Why the last invite failed."""

    UNKNOWN_ERROR = -1
    NONE = 0
    PLAYER_OFFLINE = 1
    INVITE_DECLINED = 2
    INVITE_TIMEOUT = 3
    CANNOT_INVITE_SELF = 4
    PARTY_FULL = 5
    ENTER_PSEUDO = 6


class ProfileWaiting(Enum):
    """What the popup waits for from the lobby."""

    NOTHING = "nothing"
    INVITE = "invite"  # the answer of the invited player
    LEAVE = "leave"  # the party to be split


class ProfilePopupViewModel:
    """
    The profile popup, opened from the main menu.

    Alone, the player types a pseudo and invites them; in a party, they can leave it.
    The answers of the lobby are followed (``tasks``) while the popup waits for them; ``tick``
    (called at each frame) only animates the waiting dots and gives up waiting after a while.

    Attributes:
        MAX_LENGTH (int): The maximum number of characters of a pseudo.
        INVITE_TIMEOUT_MS (int): How long the popup waits for the answer of the invited player.
        LEAVE_TIMEOUT_MS (int): How long the popup waits for the party to be split.
        DOT_MS (int): How long each step of the waiting dots lasts.
        party_service (IPartyService): The lobby.
        session (Session): Who is logged in, and their partner.
        in_party (bool): Whether the player was in a party when the popup opened.
        on_closed (Callable[[], object]): Called once the popup is closed.
        closed (bool): Whether the popup is closed.
        query (Observable[str]): The typed pseudo.
        message (Observable[InviteMessages]): Why the last invite failed.
        leave_error (Observable[LeaveError]): Why leaving the party failed.
        waiting (Observable[ProfileWaiting]): What the popup waits for from the lobby.
        dots (Observable[int]): The number of animated dots after the waiting message (0 to 3).
        tasks (Tasks): What the popup follows in the lobby, cancelled when it closes.
    """

    MAX_LENGTH: int = 32
    INVITE_TIMEOUT_MS: int = 30000
    LEAVE_TIMEOUT_MS: int = 5000
    DOT_MS: int = 300

    PARTY_ERROR_MESSAGE: ClassVar[dict[PartyError, InviteMessages]] = {
        PartyError.OTHER: InviteMessages.UNKNOWN_ERROR,
        PartyError.NONE: InviteMessages.UNKNOWN_ERROR,  # a failure without a reason
        PartyError.INVITE_DECLINED: InviteMessages.INVITE_DECLINED,
        PartyError.PLAYER_OFFLINE: InviteMessages.PLAYER_OFFLINE,
        PartyError.CANNOT_INVITE_SELF: InviteMessages.CANNOT_INVITE_SELF,
        PartyError.PARTY_FULL: InviteMessages.PARTY_FULL,
    }

    def __init__(
        self,
        party_service: IPartyService | None = None,
        session: Session | None = None,
        on_closed: Callable[[], object] = lambda: None,
        tasks: Tasks | None = None,
    ) -> None:
        """
        Create the state of the popup.

        Args:
            party_service (IPartyService | None): The lobby (the shared service if not given).
            session (Session | None): Who is logged in (the session of the shared auth service if not given).
            on_closed (Callable[[], object]): Called once the popup is closed.
            tasks (Tasks | None): Where the popup follows the lobby (a child of the screen's
                tasks, so it stops with the screen too); a new group if not given.
        """
        self.party_service = IPartyService.instance() if party_service is None else party_service
        self.session = IAuthService.instance().session if session is None else session
        self.on_closed = on_closed
        self.in_party = bool(self.session.partner)
        self.closed = False
        self.query: Observable[str] = Observable("")
        self.message: Observable[InviteMessages] = Observable(InviteMessages.NONE)
        self.leave_error: Observable[LeaveError] = Observable(LeaveError.NONE)
        self.waiting: Observable[ProfileWaiting] = Observable(self._lobby_waiting())
        self.dots: Observable[int] = Observable(0)
        self._elapsed_ms = 0
        self.tasks = Tasks() if tasks is None else tasks
        self.tasks.watch(self.party_service.invite_state, self._on_invite_state, now=False)
        self.tasks.watch(self.party_service.leave_state, self._on_leave_state, now=False)

    # --- typing ---------------------------------------------------------------------

    def type_text(self, text: str) -> bool:
        """
        Add the printable characters of a text at the end of the pseudo (not while waiting).

        Args:
            text (str): The typed text.

        Returns:
            bool: Whether the pseudo changed.
        """
        if self.waiting.value is not ProfileWaiting.NOTHING:
            return False
        added = "".join(char for char in text if char.isprintable())
        new_query = (self.query.value + added)[: self.MAX_LENGTH]
        changed = new_query != self.query.value
        self.query.value = new_query
        if changed:
            self.message.value = InviteMessages.NONE
        return changed

    def erase(self) -> bool:
        """
        Erase the last character of the pseudo (not while waiting).

        Returns:
            bool: Whether the pseudo changed.
        """
        if not self.query.value or self.waiting.value is not ProfileWaiting.NOTHING:
            return False
        self.query.value = self.query.value[:-1]
        self.message.value = InviteMessages.NONE
        return True

    # --- actions --------------------------------------------------------------------

    def invite(self) -> bool:
        """
        Invite the player whose pseudo is typed, then wait for their answer. The partner is only
        known once they accepted.

        Returns:
            bool: Whether the invite was sent.
        """
        if self.waiting.value is not ProfileWaiting.NOTHING:
            return False
        self._restart_wait()
        self.leave_error.value = LeaveError.NONE
        receiver = self.query.value.strip()
        if not receiver:
            self.message.value = InviteMessages.ENTER_PSEUDO
            return False

        sender = self.session.player or "GUEST"
        if not self.party_service.invite(sender, receiver):
            self.message.value = self._message_for_error(self.party_service.last_error)
            return False

        self.message.value = InviteMessages.NONE
        self.waiting.value = self._lobby_waiting()
        return True

    def leave_party(self) -> bool:
        """Ask the server to split both players into separate solo parties, then wait for it."""
        if self.waiting.value is ProfileWaiting.LEAVE:
            return False
        self.message.value = InviteMessages.NONE
        if not self.party_service.leave_party():
            self.leave_error.value = self.party_service.last_leave_error
            return False
        self._restart_wait()
        self.leave_error.value = LeaveError.NONE
        self.waiting.value = self._lobby_waiting()
        return True

    def close(self) -> None:
        """Close the popup (an invite waiting for its answer is forgotten); not while leaving the party."""
        if self.waiting.value is ProfileWaiting.LEAVE:
            return
        if self.waiting.value is ProfileWaiting.INVITE:
            self.party_service.cancel_invite()
            self.waiting.value = ProfileWaiting.NOTHING
        self._close()

    # --- answers of the lobby -------------------------------------------------------

    def _on_invite_state(self, status: PartyStatus) -> None:
        """The lobby answered the invite: the player joined (the popup closes), or not (why)."""
        if self.waiting.value is not ProfileWaiting.INVITE:
            return  # not an answer to an invite of this popup
        if status is PartyStatus.ACCEPTED:
            self.session.partner = self.query.value.strip()
            self.leave_error.value = LeaveError.NONE
            self.waiting.value = ProfileWaiting.NOTHING
            self._close()
        elif status is PartyStatus.ERROR:
            self.message.value = self._message_for_error(self.party_service.last_error)
            self.waiting.value = ProfileWaiting.NOTHING

    def _on_leave_state(self, status: str) -> None:
        """The lobby split the party (the popup closes), or could not (why)."""
        if self.waiting.value is not ProfileWaiting.LEAVE:
            return  # not an answer to a request of this popup
        if status == "DONE":
            self.session.partner = None
            self.leave_error.value = LeaveError.NONE
            self.waiting.value = ProfileWaiting.NOTHING
            self._close()
        elif status == "ERROR":
            self.leave_error.value = self.party_service.last_leave_error
            self.message.value = InviteMessages.NONE
            self.waiting.value = ProfileWaiting.NOTHING

    def tick(self, dt_ms: int) -> None:
        """
        Called at each frame while the popup is open: animate the waiting dots, and give up
        when the invited player or the lobby does not answer in time.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        waiting = self.waiting.value
        if self.closed or waiting is ProfileWaiting.NOTHING:
            return
        self._elapsed_ms += dt_ms
        if waiting is ProfileWaiting.INVITE:
            if self._elapsed_ms >= self.INVITE_TIMEOUT_MS:
                self.waiting.value = ProfileWaiting.NOTHING
                self.party_service.cancel_invite()  # a late answer is ignored
                self.message.value = InviteMessages.INVITE_TIMEOUT
            else:
                self.dots.value = (self._elapsed_ms // self.DOT_MS) % 4
        elif self._elapsed_ms >= self.LEAVE_TIMEOUT_MS:
            self.party_service.give_up_leave()  # told to _on_leave_state

    @classmethod
    def _message_for_error(cls, error_code: PartyError | str) -> InviteMessages:
        """Map API enum values and wire-format error names to popup messages."""
        if isinstance(error_code, str):
            error_code = PartyError.__members__.get(error_code, PartyError.OTHER)
        return cls.PARTY_ERROR_MESSAGE.get(error_code, InviteMessages.UNKNOWN_ERROR)

    # --- helpers --------------------------------------------------------------------

    def _lobby_waiting(self) -> ProfileWaiting:
        """What the lobby says the popup waits for."""
        service = self.party_service
        if service.leave_status == "PENDING":
            return ProfileWaiting.LEAVE
        if service.invite_status is PartyStatus.PENDING:
            return ProfileWaiting.INVITE
        return ProfileWaiting.NOTHING

    def _restart_wait(self) -> None:
        self._elapsed_ms = 0
        self.dots.value = 0

    def _close(self) -> None:
        if not self.closed:
            self.closed = True
            self.tasks.cancel()  # the lobby is no longer followed
            self.on_closed()
