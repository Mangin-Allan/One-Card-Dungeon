"""State of the profile popup of the home screen: invite a player by exact pseudo."""

from ocd_app.services.IAuthService import IAuthService
from ocd_app.services.IPartyService import IPartyService
from ocd_app.services.Session import Session

_INVITE_MESSAGES: dict[str, str] = {
    "PLAYER_OFFLINE": "PLAYER IS OFFLINE",
    "INVITE_DECLINED": "INVITE DECLINED",
    "INVITE_TIMEOUT": "NO RESPONSE FROM PLAYER",
    "CANNOT_INVITE_SELF": "YOU CANNOT INVITE YOURSELF",
    "PARTY_FULL": "PARTY IS ALREADY FULL",
}


class ProfilePopupViewModel:
    """
    The pseudo input field and the status message when inviting a player.
    """

    MAX_LENGTH: int = 16

    def __init__(self, party_service: IPartyService | None = None, session: Session | None = None) -> None:
        self.party_service = IPartyService.instance() if party_service is None else party_service
        self.session = IAuthService.instance().session if session is None else session
        self.query: str = ""
        self.message: str = ""

    def type_text(self, text: str) -> bool:
        """Ajoute du texte dans le champ pseudo sans afficher de liste de joueurs."""
        added = "".join(char for char in text if char.isprintable())
        new_query = (self.query + added)[: self.MAX_LENGTH]
        changed = new_query != self.query
        self.query = new_query
        if changed:
            self.message = ""
        return changed

    def erase(self) -> bool:
        """Efface le dernier caractère saisi."""
        if not self.query:
            return False
        self.query = self.query[:-1]
        self.message = ""
        return True

    def invite(self) -> bool:
        """Envoie l'invitation au pseudo exact tapé dans self.query."""
        receiver = self.query.strip()
        if not receiver:
            self.message = "ENTER A PSEUDO"
            return False

        sender = self.session.player or "GUEST"
        if not self.party_service.invite(sender, receiver):
            error_code = getattr(self.party_service, "last_error", "PLAYER_OFFLINE")
            self.message = _INVITE_MESSAGES.get(error_code, "PLAYER IS OFFLINE")
            return False

        self.message = ""
        self.session.partner = receiver
        return True