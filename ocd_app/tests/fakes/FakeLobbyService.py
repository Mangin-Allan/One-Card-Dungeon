from typing import Any

from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.shared.IPartyService import IPartyService


class FakeLobbyService(IPartyService):
    """
    A party of two players kept in memory, for the tests: nothing is sent to the game server.

    Attributes:
        party (dict[str, Any]): The party, as the game server describes it.
        launch_modes (list[tuple[str, str | None, dict[str, Any] | None]]): Every launch mode set, in order.
        launched (int): How many times the game was launched.
        refuse_launch (bool): When True, the game server refuses to launch the game.
    """

    def __init__(self, leader: str, guest: str) -> None:
        super().__init__()
        self.party = {"leader": leader, "members": [leader, guest]}
        self.launch_modes: list[tuple[str, str | None, dict[str, Any] | None]] = []
        self.launched = 0
        self.refuse_launch = False

    def search(self, text: str, exclude: str | None) -> list[str]:
        return []

    def invite(self, sender: str, receiver: str) -> bool:
        self.invite_status = PartyStatus.PENDING  # as the real lobby: the answer comes later
        return True

    def set_launch_mode(
        self, mode: str, save_id: str | None = None, save_data: dict[str, Any] | None = None
    ) -> None:
        self.launch_modes.append((mode, save_id, save_data))

    def launch_game(self) -> dict[str, Any]:
        if self.refuse_launch:
            raise OSError("refused")
        self.launched += 1
        return {}
