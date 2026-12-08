"""State of the profile popup of the home screen: invite a player by exact pseudo, or leave the party."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum
from typing import ClassVar

from ocd_app.services.PartyError import PartyError
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.ui.Observable import Observable


class InviteMessages(Enum):
    UNKNOW_ERROR = -1
    NONE = 0,
    PLAYER_OFFLINE = 1,
    INVITE_DECLINED = 2,
    INVITE_TIMEOUT = 3,
    CANNOT_INVITE_SELF = 4,
    PARTY_FULL = 5,
    ENTER_PSEUDO = 6,


class ProfileWaiting(Enum):
    """What the popup waits for from the lobby."""

    NOTHING = "nothing"
    INVITE = "invite"  # the answer of the invited player
    LEAVE = "leave"  # the party to be split


_LEAVE_ERROR_KEYS: dict[str, str] = {
    "CONNECTION_LOST": "profile_leave_connection_lost",
    "NOT_IN_PARTY": "profile_leave_not_in_party",
    "CANNOT_LEAVE_DURING_SETUP": "profile_leave_during_setup",
    "LEAVE_PARTY_NOT_CONFIRMED": "profile_leave_not_confirmed",
}


class ProfilePopupViewModel:
    """
    The profile popup, opened from the main menu.

    Alone, the player types a pseudo and invites them; in a party, they can leave it.
    The answers of the lobby come in the background: ``poll`` (called at each frame) reads them.

    Attributes:
        MAX_LENGTH (int): The maximum number of characters of a pseudo.
        LEAVE_TIMEOUT_MS (int): How long the popup waits for the party to be split.
        DOT_MS (int): How long each step of the waiting dots lasts.
        party_service (IPartyService): The lobby.
        session (Session): Who is logged in, and their partner.
        in_party (bool): Whether the player was in a party when the popup opened.
        on_closed (Callable[[], object]): Called once the popup is closed.
        closed (bool): Whether the popup is closed.
        query (Observable[str]): The typed pseudo.
        message (Observable[InviteMessages]): Why the last invite failed.
        leave_error (Observable[str | None]): The translation key of why leaving the party failed.
        waiting (Observable[ProfileWaiting]): What the popup waits for from the lobby.
        dots (Observable[int]): The number of animated dots after the waiting message (0 to 3).
    """

    MAX_LENGTH: int = 32
    LEAVE_TIMEOUT_MS: int = 5000
    DOT_MS: int = 300

    PARTY_ERROR_MESSAGE: ClassVar[dict[PartyError, InviteMessages]] = {
        PartyError.OTHER: InviteMessages.UNKNOW_ERROR,
        PartyError.NONE: InviteMessages.ENTER_PSEUDO,
        PartyError.INVITE_DECLINED: InviteMessages.INVITE_DECLINED,
        PartyError.PLAYER_OFFLINE: InviteMessages.PLAYER_OFFLINE,
        PartyError.CANNOT_INVITE_SELF: InviteMessages.CANNOT_INVITE_SELF,
        PartyError.PARTY_FULL: InviteMessages.PARTY_FULL
    }

    def __init__(
        self,
        party_service: IPartyService | None = None,
        session: Session | None = None,
        on_closed: Callable[[], object] = lambda: None,
    ) -> None:
        """
        Create the state of the popup.

        Args:
            party_service (IPartyService | None): The lobby (the shared service if not given).
            session (Session | None): Who is logged in (the session of the shared auth service if not given).
            on_closed (Callable[[], object]): Called once the popup is closed.
        """
        self.party_service = IPartyService.instance() if party_service is None else party_service
        self.session = IAuthService.instance().session if session is None else session
        self.on_closed = on_closed
        self.in_party = bool(self.session.partner)
        self.closed = False
        self.query: Observable[str] = Observable("")
        self.message: Observable[InviteMessages] = Observable(InviteMessages.NONE)
        self.leave_error: Observable[str | None] = Observable(None)
        self.waiting: Observable[ProfileWaiting] = Observable(self._lobby_waiting())
        self.dots: Observable[int] = Observable(0)
        self._elapsed_ms = 0

    # --- typing ---------------------------------------------------------------------

    def type_text(self, text: str) -> bool:
        """Ajoute du texte dans le champ pseudo sans afficher de liste de joueurs."""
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
        """Efface le dernier caractère saisi."""
        if not self.query.value or self.waiting.value is not ProfileWaiting.NOTHING:
            return False
        self.query.value = self.query.value[:-1]
        self.message.value = InviteMessages.NONE
        return True

    # --- actions --------------------------------------------------------------------

    def invite(self) -> bool:
        """Envoie l'invitation au pseudo exact tapé dans self.query, puis attend la réponse."""
        if self.waiting.value is not ProfileWaiting.NOTHING:
            return False
        self._restart_wait()
        self.leave_error.value = None
        receiver = self.query.value.strip()
        if not receiver:
            self.message.value = InviteMessages.ENTER_PSEUDO # "ENTER A PSEUDO"
            return False

        sender = self.session.player or "GUEST"
        if not self.party_service.invite(sender, receiver):
            self.message.value = self._message_for_error(self.party_service.last_error)
            return False

        self.message.value = InviteMessages.NONE
        self.session.partner = receiver
        self.waiting.value = self._lobby_waiting()
        return True

    def leave_party(self) -> bool:
        """Ask the server to split both players into separate solo parties, then wait for it."""
        if self.waiting.value is ProfileWaiting.LEAVE:
            return False
        service = self.party_service
        self.message.value = InviteMessages.NONE
        if not service.leave_party():
            service.leave_status = "IDLE"
            self.leave_error.value = self.leave_error_key(self._last_error())
            return False
        self._restart_wait()
        self.leave_error.value = None
        self.waiting.value = self._lobby_waiting()
        return True

    def close(self) -> None:
        """Close the popup (an invite waiting for its answer is forgotten); not while leaving the party."""
        if self.waiting.value is ProfileWaiting.LEAVE:
            return
        if self.waiting.value is ProfileWaiting.INVITE:
            self.party_service.invite_status = PartyStatus.IDLE
            self.waiting.value = ProfileWaiting.NOTHING
        self._close()

    # --- answers of the lobby -------------------------------------------------------

    def poll(self, dt_ms: int = 16) -> None:
        """
        Read the answers of the lobby (called at each frame): the invite accepted or refused,
        the party split or not.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        if self.closed:
            return
        service = self.party_service
        leave_status = getattr(service, "leave_status", "IDLE")
        if leave_status == "DONE":
            service.leave_status = "IDLE"
            self.session.partner = None
            self.leave_error.value = None
            self.waiting.value = ProfileWaiting.NOTHING
            self._close()
            return
        if leave_status == "ERROR":
            service.leave_status = "IDLE"
            self.leave_error.value = self.leave_error_key(self._last_error())
            self.message.value = InviteMessages.NONE
            self.waiting.value = ProfileWaiting.NOTHING
            return
        if leave_status == "PENDING":
            self.waiting.value = ProfileWaiting.LEAVE
            self._elapsed_ms += dt_ms
            if self._elapsed_ms >= self.LEAVE_TIMEOUT_MS:
                service.leave_status = "ERROR"
                service.last_error_message = "CONNECTION_LOST"
            return

        status = getattr(service, "invite_status", PartyStatus.IDLE)
        if status is PartyStatus.ACCEPTED or status == "ACCEPTED":
            service.invite_status = PartyStatus.IDLE
            self.session.partner = self.query.value.strip()
            self.leave_error.value = None
            self.waiting.value = ProfileWaiting.NOTHING
            self._close()
        elif status is PartyStatus.ERROR or status == "ERROR":
            service.invite_status = PartyStatus.IDLE
            self.message.value = self.get_error()
            self.waiting.value = ProfileWaiting.NOTHING
        elif status is PartyStatus.PENDING or status == "PENDING":
            self.waiting.value = ProfileWaiting.INVITE
            self._elapsed_ms += dt_ms
            self.dots.value = (self._elapsed_ms // self.DOT_MS) % 4
        else:
            self.waiting.value = ProfileWaiting.NOTHING

    def get_error(self) -> InviteMessages:
        return self._message_for_error(self.party_service.last_error)

    @staticmethod
    def leave_error_key(error: str) -> str:
        """
        The translation key that explains why leaving the party failed.

        Args:
            error (str): The error of the lobby (a code, or the message of an old server).

        Returns:
            str: The translation key.
        """
        if "LEAVE_PARTY" in error and ("inconnu" in error.lower() or "unknown" in error.lower()):
            return "profile_leave_server_update"  # the server does not know how to leave a party yet
        return _LEAVE_ERROR_KEYS.get(error, "profile_leave_failed")

    @classmethod
    def _message_for_error(cls, error_code: PartyError | str) -> InviteMessages:
        """Map API enum values and wire-format error names to popup messages."""
        if isinstance(error_code, str):
            error_code = PartyError.__members__.get(error_code, PartyError.OTHER)
        return cls.PARTY_ERROR_MESSAGE.get(error_code, InviteMessages.UNKNOW_ERROR)

    # --- helpers --------------------------------------------------------------------

    def _lobby_waiting(self) -> ProfileWaiting:
        """What the lobby says the popup waits for."""
        service = self.party_service
        if getattr(service, "leave_status", "IDLE") == "PENDING":
            return ProfileWaiting.LEAVE
        status = getattr(service, "invite_status", PartyStatus.IDLE)
        if status is PartyStatus.PENDING or status == "PENDING":
            return ProfileWaiting.INVITE
        return ProfileWaiting.NOTHING

    def _last_error(self) -> str:
        service = self.party_service
        error: object = getattr(service, "last_error_message", "") or getattr(service, "last_error", "")
        return str(getattr(error, "name", error))

    def _restart_wait(self) -> None:
        self._elapsed_ms = 0
        self.dots.value = 0

    def _close(self) -> None:
        if not self.closed:
            self.closed = True
            self.on_closed()
