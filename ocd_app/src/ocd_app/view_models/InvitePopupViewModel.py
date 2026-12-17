"""State of the invite popup of the home screen: an invite received from another player, to answer."""

from __future__ import annotations

from collections.abc import Callable

from ocd_app.services.PartyInvite import PartyInvite
from ocd_app.shared.IPartyService import IPartyService


class InvitePopupViewModel:
    """
    The invite received from another player, waiting for an answer.

    Answering takes the invite out of the lobby (``invites``): the menu then closes the popup, or
    shows the next invite.

    Attributes:
        invite (PartyInvite): The invite shown.
        party_service (IPartyService): The lobby.
        on_accepted (Callable[[], object]): Called once the invite is accepted (the menu waits to
            join the party).

    Methods:
        accept(self) -> None:
            Join the party of the player who invited.
        decline(self) -> None:
            Refuse the invite.
    """

    def __init__(
        self,
        invite: PartyInvite,
        party_service: IPartyService | None = None,
        on_accepted: Callable[[], object] = lambda: None,
    ) -> None:
        """
        Create the state of the popup.

        Args:
            invite (PartyInvite): The invite shown.
            party_service (IPartyService | None): The lobby (the shared service if not given).
            on_accepted (Callable[[], object]): Called once the invite is accepted.
        """
        self.invite = invite
        self.party_service = IPartyService.instance() if party_service is None else party_service
        self.on_accepted = on_accepted

    def accept(self) -> None:
        """Join the party of the player who invited."""
        self.party_service.accept_invite(self.invite.invite_id)
        self.on_accepted()

    def decline(self) -> None:
        """Refuse the invite."""
        self.party_service.decline_invite(self.invite.invite_id)
