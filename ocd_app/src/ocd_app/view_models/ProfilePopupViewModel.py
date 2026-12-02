"""State of the profile popup of the home screen: invite a player by exact pseudo."""

from enum import Enum
from typing import ClassVar

from ocd_app.services.PartyError import PartyError
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService


class InviteMessages(Enum):
    UNKNOW_ERROR = -1
    NONE = 0,
    PLAYER_OFFLINE = 1,
    INVITE_DECLINED = 2,
    INVITE_TIMEOUT = 3,
    CANNOT_INVITE_SELF = 4,
    PARTY_FULL = 5,
    ENTER_PSEUDO = 6,


# INVITE_MESSAGES: dict[str, str] = {
#     "PLAYER_OFFLINE": "PLAYER IS OFFLINE",
#     "INVITE_DECLINED": "INVITE DECLINED",
#     "INVITE_TIMEOUT": "NO RESPONSE FROM PLAYER",
#     "CANNOT_INVITE_SELF": "YOU CANNOT INVITE YOURSELF",
#     "PARTY_FULL": "PARTY IS ALREADY FULL",
# }


class ProfilePopupViewModel:
    """
    The pseudo input field and the status message when inviting a player.
    """

    MAX_LENGTH: int = 32

    PARTY_ERROR_MESSAGE: ClassVar[dict[PartyError, InviteMessages]] = {
        PartyError.OTHER: InviteMessages.UNKNOW_ERROR,
        PartyError.NONE: InviteMessages.ENTER_PSEUDO,
        PartyError.INVITE_DECLINED: InviteMessages.INVITE_DECLINED,
        PartyError.PLAYER_OFFLINE: InviteMessages.PLAYER_OFFLINE,
        PartyError.CANNOT_INVITE_SELF: InviteMessages.CANNOT_INVITE_SELF,
        PartyError.PARTY_FULL: InviteMessages.PARTY_FULL
    }

    def __init__(self, party_service: IPartyService | None = None, session: Session | None = None) -> None:
        self.party_service = IPartyService.instance() if party_service is None else party_service
        self.session = IAuthService.instance().session if session is None else session
        self.query: str = ""
        self.message: InviteMessages = InviteMessages.NONE

    def type_text(self, text: str) -> bool:
        """Ajoute du texte dans le champ pseudo sans afficher de liste de joueurs."""
        added = "".join(char for char in text if char.isprintable())
        new_query = (self.query + added)[: self.MAX_LENGTH]
        changed = new_query != self.query
        self.query = new_query
        if changed:
            self.message = InviteMessages.NONE
        return changed

    def erase(self) -> bool:
        """Efface le dernier caractère saisi."""
        if not self.query:
            return False
        self.query = self.query[:-1]
        self.message = InviteMessages.NONE
        return True
        

    def invite(self) -> bool:
        """Envoie l'invitation au pseudo exact tapé dans self.query."""
        receiver = self.query.strip()
        if not receiver:
            self.message = InviteMessages.ENTER_PSEUDO # "ENTER A PSEUDO"
            return False

        sender = self.session.player or "GUEST"
        if not self.party_service.invite(sender, receiver):
            self.message = self._message_for_error(self.party_service.last_error)
            return False

        self.message = InviteMessages.NONE
        self.session.partner = receiver
        return True

    def get_error(self) -> InviteMessages:
        return self._message_for_error(self.party_service.last_error)

    @classmethod
    def _message_for_error(cls, error_code: PartyError | str) -> InviteMessages:
        """Map API enum values and wire-format error names to popup messages."""
        if isinstance(error_code, str):
            error_code = PartyError.__members__.get(error_code, PartyError.OTHER)
        return cls.PARTY_ERROR_MESSAGE.get(error_code, InviteMessages.UNKNOW_ERROR)