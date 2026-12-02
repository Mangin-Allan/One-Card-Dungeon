"""Unit tests for the Socket.IO server handlers (lobby and game channels)."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from ocd_api_websocket.realtime import sio_server
from ocd_api_websocket.realtime.lobby_manager import LobbyManager
from ocd_api_websocket.realtime.RoomManager import RoomManager
from ocd_lib.actions.interfaces.IReversibleAction import IReversibleAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.models.board.Map import Map
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


def _make_token(sub: str = "Alice", secret: str = "test-secret") -> str:
    return jwt.encode(
        {"sub": sub, "exp": datetime.now(UTC) + timedelta(hours=1)},
        secret,
        algorithm="HS256",
    )


class FakeSocketIOServer:
    """In-memory stub replacing `sio_server.sio` for deterministic handler testing."""

    def __init__(self) -> None:
        self.handlers: dict[str, Callable[..., Any]] = {}
        self.sessions: dict[str, dict[str, Any]] = {}
        self.emitted: list[tuple[str | None, str, dict[str, Any]]] = []

    def on(
        self,
        event: str,
        handler: Callable[..., Any] | None = None,
        namespace: str | None = None,
    ) -> Any:
        if handler is not None:
            self.handlers[event] = handler
        return handler

    async def emit(
        self,
        event: str,
        data: Any = None,
        to: str | None = None,
        room: str | None = None,
        skip_sid: str | list[str] | None = None,
        namespace: str | None = None,
        callback: Callable[..., Any] | None = None,
        ignore_queue: bool = False,
    ) -> None:
        self.emitted.append((to, event, data))

    async def save_session(
        self,
        sid: str,
        session: dict[str, Any],
        namespace: str | None = None,
    ) -> None:
        self.sessions[sid] = dict(session)

    async def get_session(
        self,
        sid: str,
        namespace: str | None = None,
    ) -> dict[str, Any] | None:
        return self.sessions.get(sid)

    def messages_for(self, sid: str) -> list[dict[str, Any]]:
        return [payload for target, evt, payload in self.emitted if target == sid and evt == "server_message"]

    def clear_emitted(self) -> None:
        self.emitted.clear()


@pytest.fixture
def sio_env(monkeypatch: pytest.MonkeyPatch) -> tuple[FakeSocketIOServer, LobbyManager, RoomManager]:
    fake_sio = FakeSocketIOServer()
    monkeypatch.setattr(sio_server, "sio", fake_sio)
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-secret")

    lobby_manager = LobbyManager()
    room_manager = RoomManager()
    app_state = SimpleNamespace(lobby_manager=lobby_manager, room_manager=room_manager)

    sio_server.register_sio_handlers(app_state)
    return fake_sio, lobby_manager, room_manager


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


class ReverseProbe(IReversibleAction):
    def __init__(self, player: int) -> None:
        super().__init__(player)
        self.reversed = False

    def reverse(self, current_map: Map) -> None:
        self.reversed = True


# ---------------------------------------------------------------------------
# 1. TESTS DE CONNEXION & DÉCONNEXION
# ---------------------------------------------------------------------------


def test_connect_rejects_missing_or_invalid_auth(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    connect = fake_sio.handlers["connect"]
    token = _make_token("Alice")

    assert _run(connect("sid-1", {}, None)) is False
    assert _run(connect("sid-1", {}, {})) is False
    assert _run(connect("sid-1", {}, {"channel": "lobby", "pseudo": "Alice"})) is False
    assert _run(connect("sid-1", {}, {"channel": "lobby", "pseudo": "Alice", "token": "bad.jwt"})) is False
    assert _run(connect("sid-1", {}, {"channel": "unknown", "token": token})) is False
    assert _run(connect("sid-1", {}, {"channel": "lobby", "token": token})) is False
    assert _run(connect("sid-1", {}, {"channel": "game", "token": token})) is False
    assert _run(connect("sid-1", {}, {"channel": "game", "room_id": "missing", "player_index": 0, "token": token})) is False


def test_lobby_connect_and_disconnect_lifecycle(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, _ = sio_env
    connect = fake_sio.handlers["connect"]
    disconnect = fake_sio.handlers["disconnect"]
    token = _make_token("Alice")

    accepted = _run(connect("sid-alice", {}, {"channel": "lobby", "pseudo": "Alice", "token": token}))
    assert accepted is True
    assert "Alice" in lobby_manager.online_players
    assert fake_sio.sessions["sid-alice"]["channel"] == "lobby"
    assert fake_sio.sessions["sid-alice"]["pseudo"] == "Alice"

    msgs = fake_sio.messages_for("sid-alice")
    assert len(msgs) == 1
    assert msgs[0]["type"] == "PARTY_UPDATED"
    assert msgs[0]["party"]["leader"] == "Alice"

    _run(disconnect("sid-alice"))
    assert "Alice" not in lobby_manager.online_players


def test_lobby_client_can_leave_and_both_members_receive_solo_parties(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, _ = sio_env

    async def scenario() -> None:
        connect = fake_sio.handlers["connect"]
        await connect("sid-alice", {}, {"channel": "lobby", "pseudo": "Alice", "token": _make_token("Alice")})
        await connect("sid-bob", {}, {"channel": "lobby", "pseudo": "Bob", "token": _make_token("Bob")})
        invite = await lobby_manager.send_invite("Alice", "Bob")
        await lobby_manager.accept_invite(invite.invite_id, "Bob")
        fake_sio.clear_emitted()

        await fake_sio.handlers["client_message"]("sid-bob", {"type": "LEAVE_PARTY"})

    _run(scenario())

    assert lobby_manager.get_party_by_player("Alice").members == ["Alice"]
    assert lobby_manager.get_party_by_player("Bob").members == ["Bob"]
    assert fake_sio.messages_for("sid-alice")[0]["party"]["members"] == ["Alice"]
    assert fake_sio.messages_for("sid-bob")[0]["party"]["members"] == ["Bob"]


def test_game_connect_invalid_player_index_and_valid_lifecycle(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    connect = fake_sio.handlers["connect"]
    disconnect = fake_sio.handlers["disconnect"]
    token = _make_token("Alice")

    party = _run(lobby_manager.connect("Alice", "sid-lobby-alice"))
    room = room_manager.create_room(party)

    # Index invalide
    assert _run(connect("sid-bad", {}, {"channel": "game", "room_id": room.room_id, "player_index": 5, "token": token})) is False

    # Connexion valide au slot 0
    assert _run(connect("sid-game-0", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": token})) is True
    assert room.sids[0] == "sid-game-0"

    msgs = fake_sio.messages_for("sid-game-0")
    assert [msg["type"] for msg in msgs] == ["FULL_STATE", "TURN_STARTED"]
    assert msgs[0]["room_id"] == room.room_id
    assert msgs[0]["player_pseudos"] == ["Alice"]

    # Connexion coupée : la partie attend le retour du joueur (RECONNECT_GRACE_SECONDS)
    _run(disconnect("sid-game-0"))
    assert 0 not in room.sids
    assert room_manager.get_room(room.room_id) is room


def _game_of_alice_and_bob(
    fake_sio: FakeSocketIOServer, lobby_manager: LobbyManager, room_manager: RoomManager
) -> Any:
    """A game of Alice (player 1) and Bob (player 2), both connected to it."""
    connect = fake_sio.handlers["connect"]

    async def scenario() -> Any:
        await lobby_manager.connect("Alice", "sid-la")
        await lobby_manager.connect("Bob", "sid-lb")
        inv = await lobby_manager.send_invite("Alice", "Bob")
        room = room_manager.create_room(await lobby_manager.accept_invite(inv.invite_id, "Bob"))
        await connect("sid-g0", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": _make_token("Alice")})
        await connect("sid-g1", {}, {"channel": "game", "room_id": room.room_id, "player_index": 1, "token": _make_token("Bob")})
        return room

    room = _run(scenario())
    fake_sio.clear_emitted()
    return room


def test_a_player_leaving_ends_the_game_for_the_other_at_once(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    room = _game_of_alice_and_bob(fake_sio, lobby_manager, room_manager)

    async def scenario() -> None:
        await fake_sio.handlers["client_message"]("sid-g0", {"action": "LEAVE"})
        await fake_sio.handlers["disconnect"]("sid-g0", "client disconnect")

    _run(scenario())

    assert fake_sio.messages_for("sid-g1") == [{"type": "GAME_ENDED", "pseudo": "Alice"}]
    assert room_manager.get_room(room.room_id) is None


def test_a_cut_connection_ends_the_game_if_the_player_does_not_come_back(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    room = _game_of_alice_and_bob(fake_sio, lobby_manager, room_manager)
    monkeypatch.setattr(sio_server, "RECONNECT_GRACE_SECONDS", 0.01)

    async def scenario() -> None:
        await fake_sio.handlers["disconnect"]("sid-g0", "transport close")
        assert room_manager.get_room(room.room_id) is room  # waits for the player
        assert fake_sio.messages_for("sid-g1") == []
        await asyncio.sleep(0.05)

    _run(scenario())

    assert fake_sio.messages_for("sid-g1") == [{"type": "GAME_ENDED", "pseudo": "Alice"}]
    assert room_manager.get_room(room.room_id) is None


def test_a_player_coming_back_in_time_goes_on_with_the_game(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    room = _game_of_alice_and_bob(fake_sio, lobby_manager, room_manager)
    monkeypatch.setattr(sio_server, "RECONNECT_GRACE_SECONDS", 0.05)

    async def scenario() -> None:
        await fake_sio.handlers["disconnect"]("sid-g0", "transport close")
        await fake_sio.handlers["connect"](
            "sid-g0-bis", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": _make_token("Alice")}
        )
        await asyncio.sleep(0.1)

    _run(scenario())

    assert room_manager.get_room(room.room_id) is room
    assert room.sids[0] == "sid-g0-bis"
    assert fake_sio.messages_for("sid-g1") == []
    assert fake_sio.messages_for("sid-g0-bis")[0]["type"] == "FULL_STATE"  # the game where it was


def test_a_player_back_after_a_crash_is_sent_back_into_the_party_and_the_game(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    room = _game_of_alice_and_bob(fake_sio, lobby_manager, room_manager)
    monkeypatch.setattr(sio_server, "RECONNECT_GRACE_SECONDS", 0.05)
    handlers = fake_sio.handlers

    async def scenario() -> None:
        # Alice's game crashes: both her sockets close, Bob is left alone in the lobby.
        await handlers["disconnect"]("sid-g0", "transport close")
        await handlers["disconnect"]("sid-la", "transport close")
        bob_party = lobby_manager.get_party_by_player("Bob")
        assert bob_party is not None and bob_party.members == ["Bob"]

        # She logs in again in time: back in the party, and told to join the game.
        await handlers["connect"]("sid-la-2", {}, {"channel": "lobby", "pseudo": "Alice", "token": _make_token("Alice")})
        await handlers["connect"](
            "sid-g0-2", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": _make_token("Alice")}
        )
        await asyncio.sleep(0.1)

    _run(scenario())

    party = lobby_manager.get_party_by_player("Alice")
    assert party is not None and party.members == ["Alice", "Bob"] and party.leader == "Alice"
    assert lobby_manager.get_party_by_player("Bob") is party
    alice = fake_sio.messages_for("sid-la-2")
    assert [m["type"] for m in alice] == ["PARTY_UPDATED", "GAME_READY"]
    assert alice[0]["party"]["members"] == ["Alice", "Bob"]
    assert alice[1]["room_id"] == room.room_id and alice[1]["player_index"] == 0
    assert isinstance(alice[1]["save_data"], dict)  # the board, to open the game screen
    assert fake_sio.messages_for("sid-lb")[-1]["party"]["members"] == ["Alice", "Bob"]
    assert room_manager.get_room(room.room_id) is room  # the game goes on
    assert {"type": "GAME_ENDED", "pseudo": "Alice"} not in fake_sio.messages_for("sid-g1")


def test_a_player_logging_in_is_not_sent_into_a_game_they_never_joined(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env

    async def scenario() -> None:
        await lobby_manager.connect("Alice", "sid-la")
        await lobby_manager.connect("Bob", "sid-lb")
        inv = await lobby_manager.send_invite("Alice", "Bob")
        room_manager.create_room(await lobby_manager.accept_invite(inv.invite_id, "Bob"))
        await fake_sio.handlers["disconnect"]("sid-la", "transport close")
        await fake_sio.handlers["connect"]("sid-la-2", {}, {"channel": "lobby", "pseudo": "Alice", "token": _make_token("Alice")})

    _run(scenario())

    assert [m["type"] for m in fake_sio.messages_for("sid-la-2")] == ["PARTY_UPDATED"]


def test_player_1_gets_the_game_at_the_start_of_each_turn_for_its_autosave(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    connect = fake_sio.handlers["connect"]
    on_msg = fake_sio.handlers["client_message"]
    _run(lobby_manager.connect("Alice", "sid-la"))
    _run(lobby_manager.connect("Bob", "sid-lb"))
    inv = _run(lobby_manager.send_invite("Alice", "Bob"))
    room = room_manager.create_room(_run(lobby_manager.accept_invite(inv.invite_id, "Bob")))
    _run(connect("sid-g0", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": _make_token("Alice")}))
    _run(connect("sid-g1", {}, {"channel": "game", "room_id": room.room_id, "player_index": 1, "token": _make_token("Bob")}))

    def turn_saves(sid: str) -> list[dict[str, Any]]:
        return [msg for msg in fake_sio.messages_for(sid) if msg["type"] == "TURN_STARTED"]

    # Connected at the start of the first turn: player 1 gets the game, player 2 doesn't save.
    assert len(turn_saves("sid-g0")) == 1
    assert turn_saves("sid-g0")[0]["save_data"]["players"]
    assert turn_saves("sid-g1") == []

    # The dice rolled during the turn don't send it again: it is the game before the dice.
    _run(on_msg("sid-g0", {"action": "ROLL_DICE"}))
    assert len(turn_saves("sid-g0")) == 1

    # The end of the turn of the players: the monsters play, and the game is sent at once,
    # with what the players did during their turn.
    room.game_manager.state = StatePlayer(room.game_manager.board)
    room.active_player_index = 1
    _run(on_msg("sid-g1", {"action": "NEXT_PHASE"}))
    assert isinstance(room.game_manager.state, StateMonster)
    assert len(turn_saves("sid-g0")) == 2

    # Roll Dice starts the next turn: not sent again, it is the same turn already saved after the
    # monsters (only the dice are reset); a second copy was a second write to the API each turn.
    _run(on_msg("sid-g0", {"action": "NEXT_PHASE"}))
    assert isinstance(room.game_manager.state, StateRollDice)
    assert len(turn_saves("sid-g0")) == 2

    # A new level starts on a new map: sent, with the rewards and the new map.
    gm = room.game_manager
    gm.state = StateEndLvl(gm.board)
    room.rewarded_players = {1}
    _run(on_msg("sid-g0", {"action": "REWARD_HP"}))
    assert isinstance(gm.state, StateRollDice)
    assert len(turn_saves("sid-g0")) == 3


# ---------------------------------------------------------------------------
# 2. TESTS DES MESSAGES DU LOBBY
# ---------------------------------------------------------------------------


def test_lobby_invites_and_party_configuration(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, _ = sio_env
    connect = fake_sio.handlers["connect"]
    on_msg = fake_sio.handlers["client_message"]

    _run(connect("sid-a", {}, {"channel": "lobby", "pseudo": "Alice", "token": _make_token("Alice")}))
    _run(connect("sid-b", {}, {"channel": "lobby", "pseudo": "Bob", "token": _make_token("Bob")}))
    fake_sio.clear_emitted()

    # Recherche de joueurs
    _run(on_msg("sid-a", {"type": "SEARCH_PLAYERS", "text": "bo"}))
    search_msgs = fake_sio.messages_for("sid-a")
    assert search_msgs[-1] == {"type": "SEARCH_RESULTS", "players": ["Bob"]}

    # Envoi d'invitation
    _run(on_msg("sid-a", {"type": "SEND_INVITE", "to": "Bob"}))
    alice_msgs = fake_sio.messages_for("sid-a")
    bob_msgs = fake_sio.messages_for("sid-b")
    assert alice_msgs[-1]["type"] == "INVITE_SENT"
    assert bob_msgs[-1]["type"] == "PARTY_INVITE"
    invite_id = bob_msgs[-1]["invite_id"]

    # Acceptation de l'invitation
    fake_sio.clear_emitted()
    _run(on_msg("sid-b", {"type": "ACCEPT_INVITE", "invite_id": invite_id}))
    party = lobby_manager.get_party_by_player("Alice")
    assert party is not None
    assert party.members == ["Alice", "Bob"]

    # Sélection de classe et difficulté
    available = LobbyManager.available_classes()
    _run(on_msg("sid-b", {"type": "SELECT_CLASS", "player_class": available[0]}))
    assert party.selected_classes["Bob"] == available[0]

    _run(on_msg("sid-a", {"type": "SET_DIFFICULTY", "difficulty": "MEDIUM"}))
    assert party.difficulty.value == "MEDIUM"

    _run(on_msg("sid-a", {"type": "SET_LAUNCH_MODE", "launch_mode": "newGame"}))
    assert party.in_setup is True


def test_lobby_decline_invite_and_errors(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    connect = fake_sio.handlers["connect"]
    on_msg = fake_sio.handlers["client_message"]

    _run(connect("sid-a", {}, {"channel": "lobby", "pseudo": "Alice", "token": _make_token("Alice")}))
    _run(connect("sid-b", {}, {"channel": "lobby", "pseudo": "Bob", "token": _make_token("Bob")}))

    # Invitation refusée
    _run(on_msg("sid-a", {"type": "SEND_INVITE", "to": "Bob"}))
    invite_id = fake_sio.messages_for("sid-b")[-1]["invite_id"]
    fake_sio.clear_emitted()
    _run(on_msg("sid-b", {"type": "DECLINE_INVITE", "invite_id": invite_id}))
    assert fake_sio.messages_for("sid-a")[-1]["type"] == "INVITE_DECLINED"

    # Type inconnu, KeyError et ValueError
    _run(on_msg("sid-a", {"type": "UNKNOWN_CMD"}))
    assert fake_sio.messages_for("sid-a")[-1]["type"] == "ERROR"

    _run(on_msg("sid-a", {"type": "SEND_INVITE"}))  # manque "to"
    assert "Champ obligatoire manquant" in fake_sio.messages_for("sid-a")[-1]["message"]

    _run(on_msg("sid-a", {"type": "SEND_INVITE", "to": "Alice"}))  # auto-invitation
    assert fake_sio.messages_for("sid-a")[-1]["message"] == "CANNOT_INVITE_SELF"


# ---------------------------------------------------------------------------
# 3. TESTS DU GAMEPLAY TEMPS RÉEL (SOLO & COOP)
# ---------------------------------------------------------------------------


def test_game_save_and_dice_phases_coop(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    connect = fake_sio.handlers["connect"]
    on_msg = fake_sio.handlers["client_message"]

    # Préparation d'une partie coop à 2 joueurs
    _run(lobby_manager.connect("Alice", "sid-la"))
    _run(lobby_manager.connect("Bob", "sid-lb"))
    inv = _run(lobby_manager.send_invite("Alice", "Bob"))
    party = _run(lobby_manager.accept_invite(inv.invite_id, "Bob"))
    room = room_manager.create_room(party)

    _run(connect("sid-g0", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": _make_token("Alice")}))
    _run(connect("sid-g1", {}, {"channel": "game", "room_id": room.room_id, "player_index": 1, "token": _make_token("Bob")}))
    fake_sio.clear_emitted()

    # 1. Sauvegarde
    _run(on_msg("sid-g0", {"action": "SAVE_GAME"}))
    save_msgs = fake_sio.messages_for("sid-g0")
    assert save_msgs[-1]["type"] == "GAME_SAVED"
    assert "player_pseudos" not in save_msgs[-1]["save_data"]
    assert save_msgs[-1]["save_data"]["players"]

    # Le joueur 2 ne sauvegarde pas : il n'y a qu'une sauvegarde, celle du joueur 1
    _run(on_msg("sid-g1", {"action": "SAVE_GAME"}))
    refused = fake_sio.messages_for("sid-g1")[-1]
    assert refused["type"] == "ERROR"
    assert "joueur 1" in refused["message"]

    # 2. Phase ROLL_DICE : il faut que les 2 joueurs lancent avant de passer à StateAssignDice
    assert isinstance(room.game_manager.state, StateRollDice)
    _run(on_msg("sid-g0", {"action": "ROLL_DICE"}))
    assert room.rolled_players == {0}
    assert isinstance(room.game_manager.state, StateRollDice)

    # Doublon ignoré
    _run(on_msg("sid-g0", {"action": "ROLL_DICE"}))
    assert room.rolled_players == {0}

    # Joueur 2 lance -> transition automatique vers StateAssignDice
    _run(on_msg("sid-g1", {"action": "ROLL_DICE"}))
    assert isinstance(room.game_manager.state, StateAssignDice)

    # 3. Phase ASSIGN_DICE : les 2 joueurs assignent leurs dés -> transition vers StatePlayer
    assign_payload = {
        "action": "ASSIGN_DICE",
        "move_dice_index": 0,
        "attack_dice_index": 1,
        "defense_dice_index": 2,
    }
    _run(on_msg("sid-g0", assign_payload))
    assert isinstance(room.game_manager.state, StateAssignDice)

    _run(on_msg("sid-g1", assign_payload))
    assert isinstance(room.game_manager.state, StatePlayer)
    assert room.active_player_index == 0


def test_game_turn_order_rewards_and_error_handling(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    connect = fake_sio.handlers["connect"]
    on_msg = fake_sio.handlers["client_message"]

    _run(lobby_manager.connect("Alice", "sid-la"))
    _run(lobby_manager.connect("Bob", "sid-lb"))
    inv = _run(lobby_manager.send_invite("Alice", "Bob"))
    party = _run(lobby_manager.accept_invite(inv.invite_id, "Bob"))
    room = room_manager.create_room(party)

    _run(connect("sid-g0", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": _make_token("Alice")}))
    _run(connect("sid-g1", {}, {"channel": "game", "room_id": room.room_id, "player_index": 1, "token": _make_token("Bob")}))

    gm = room.game_manager
    assert gm.board.current_map is not None

    # Passage manuel en StatePlayer pour tester l'alternance des tours
    gm.state = StatePlayer(gm.board)
    room.active_player_index = 0
    fake_sio.clear_emitted()

    # Joueur 1 tente d'agir pendant le tour de Joueur 0 -> ERROR
    _run(on_msg("sid-g1", {"action": "MOVE", "new_x": 0, "new_y": 0}))
    assert fake_sio.messages_for("sid-g1")[-1]["type"] == "ERROR"
    assert "pas votre tour" in fake_sio.messages_for("sid-g1")[-1]["message"]

    # Joueur 1 tente NEXT_PHASE hors de son tour -> ERROR
    _run(on_msg("sid-g1", {"action": "NEXT_PHASE"}))
    assert fake_sio.messages_for("sid-g1")[-1]["type"] == "ERROR"

    # Joueur 0 termine son tour -> passe à Joueur 1
    _run(on_msg("sid-g0", {"action": "NEXT_PHASE"}))
    assert room.active_player_index == 1
    assert isinstance(gm.state, StatePlayer)

    # Joueur 1 termine son tour -> passe à StateMonster
    _run(on_msg("sid-g1", {"action": "NEXT_PHASE"}))
    assert isinstance(gm.state, StateMonster)

    # Test de fin de niveau (StateEndLvl) et récompenses
    gm.state = StateEndLvl(gm.board)
    _run(on_msg("sid-g0", {"action": "REWARD_HP"}))
    assert room.rewarded_players == {0}

    # NEXT_PHASE bloqué tant que Joueur 1 n'a pas pris sa récompense
    _run(on_msg("sid-g0", {"action": "NEXT_PHASE"}))
    assert isinstance(gm.state, StateEndLvl)

    _run(on_msg("sid-g1", {"action": "REWARD_HP"}))
    _run(on_msg("sid-g0", {"action": "NEXT_PHASE"}))
    assert room.rewarded_players == set()
    assert not isinstance(gm.state, StateEndLvl)


def test_game_action_error_and_missing_room(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, lobby_manager, room_manager = sio_env
    connect = fake_sio.handlers["connect"]
    on_msg = fake_sio.handlers["client_message"]

    party = _run(lobby_manager.connect("Alice", "sid-la"))
    room = room_manager.create_room(party)
    _run(connect("sid-g0", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": _make_token("Alice")}))

    gm = room.game_manager
    gm.state = StatePlayer(gm.board)
    room.active_player_index = 0
    fake_sio.clear_emitted()

    # Déplacement invalide (hors plateau) -> capture IActionError / MoveNotValid / ArgumentError
    _run(on_msg("sid-g0", {"action": "MOVE", "new_x": -99, "new_y": -99}))
    err_msg = fake_sio.messages_for("sid-g0")[-1]
    assert err_msg["type"] == "ERROR"
    assert err_msg["error_code"] in (IActionError.__name__, "MoveNotValid", "ArgumentError")

    # Suppression de la salle en cours de partie
    room_manager.rooms.pop(room.room_id, None)
    _run(on_msg("sid-g0", {"action": "NEXT_PHASE"}))
    assert "introuvable" in fake_sio.messages_for("sid-g0")[-1]["message"]

# ---------------------------------------------------------------------------
# 4. JOUEUR MORT, SKILLS ET FIN DE NIVEAU EN COOP
# ---------------------------------------------------------------------------


def _coop_room(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
    classes: tuple[str, str] | None = None,
) -> Any:
    """A coop game of Alice (player 1) and Bob (player 2), both connected."""
    fake_sio, lobby_manager, room_manager = sio_env
    connect = fake_sio.handlers["connect"]
    _run(lobby_manager.connect("Alice", "sid-la"))
    _run(lobby_manager.connect("Bob", "sid-lb"))
    inv = _run(lobby_manager.send_invite("Alice", "Bob"))
    party = _run(lobby_manager.accept_invite(inv.invite_id, "Bob"))
    if classes is not None:
        party.selected_classes = {"Alice": classes[0], "Bob": classes[1]}
    room = room_manager.create_room(party)
    _run(connect("sid-g0", {}, {"channel": "game", "room_id": room.room_id, "player_index": 0, "token": _make_token("Alice")}))
    _run(connect("sid-g1", {}, {"channel": "game", "room_id": room.room_id, "player_index": 1, "token": _make_token("Bob")}))
    fake_sio.clear_emitted()
    return room


def test_reverse_action_is_applied_and_broadcast(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager
    gm.state = StatePlayer(gm.board)
    action = ReverseProbe(0)
    gm.state.past_actions.append(action)
    room.serializer.build_full_snapshot(gm, room)

    _run(on_msg("sid-g0", {"action": "REVERSE", "number": 1}))

    assert action.reversed
    assert gm.state.past_actions == []
    assert fake_sio.messages_for("sid-g0")[-1]["changes"]["removed_action"] == ["0"]


def test_reverse_action_from_another_player_is_rejected(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager
    gm.state = StatePlayer(gm.board)
    action = ReverseProbe(1)
    gm.state.past_actions.append(action)
    room.serializer.build_full_snapshot(gm, room)

    _run(on_msg("sid-g0", {"action": "REVERSE", "number": 1}))

    assert not action.reversed
    assert fake_sio.messages_for("sid-g0")[-1]["type"] == "ERROR"


_ASSIGN = {"action": "ASSIGN_DICE", "move_dice_index": 0, "attack_dice_index": 1, "defense_dice_index": 2}


def test_player_2_still_plays_once_player_1_is_dead(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    """Player 1 dies: player 2 keeps its index and goes on alone, player 1 is a spectator."""
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager
    gm.board.players[0].hp = 0
    gm.state = StatePlayer(gm.board)
    room.active_player_index = 1

    _run(on_msg("sid-g1", {"action": "NEXT_PHASE"}))  # monsters play
    _run(on_msg("sid-g1", {"action": "NEXT_PHASE"}))  # new turn
    _run(on_msg("sid-g1", {"action": "ROLL_DICE"}))

    assert len(gm.board.current_map.players) == 2
    assert isinstance(gm.state, StateAssignDice)  # the dead player doesn't roll
    _run(on_msg("sid-g1", _ASSIGN))
    assert isinstance(gm.state, StatePlayer)
    assert room.active_player_index == 1
    assert all(msg["type"] != "ERROR" for msg in fake_sio.messages_for("sid-g1"))


def test_a_dead_player_does_not_play(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager
    gm.board.players[0].hp = 0
    gm.state = StateMonster.__new__(StateMonster)  # the monsters have just played

    _run(on_msg("sid-g0", {"action": "NEXT_PHASE"}))
    _run(on_msg("sid-g0", {"action": "ROLL_DICE"}))

    assert isinstance(gm.state, StateMonster)
    assert room.rolled_players == set()


def test_the_witch_skill_rolls_her_dice_again_once(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env, ("Witch", "Barbarian"))
    gm = room.game_manager
    _run(on_msg("sid-g0", {"action": "ROLL_DICE"}))
    _run(on_msg("sid-g1", {"action": "ROLL_DICE"}))
    witch = gm.board.players[0]
    witch.dices = (1, 1, 1)
    monkeypatch.setattr("ocd_lib.actions.player_actions.WitchAction.randint", lambda a, b: 6)
    fake_sio.clear_emitted()

    _run(on_msg("sid-g0", {"action": "SKILL"}))

    assert witch.dices == (6, 6, 6)
    assert witch.skill_available is False
    delta = fake_sio.messages_for("sid-g1")[-1]
    assert delta["changes"]["players"]["0"]["dices"] == [6, 6, 6]
    assert delta["changes"]["players"]["0"]["skill_available"] is False

    _run(on_msg("sid-g0", {"action": "SKILL"}))
    assert fake_sio.messages_for("sid-g0")[-1]["type"] == "ERROR"


def test_the_ranger_puts_a_die_on_the_range_instead_of_the_move(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env, ("Ranger", "Barbarian"))
    gm = room.game_manager
    _run(on_msg("sid-g0", {"action": "ROLL_DICE"}))
    _run(on_msg("sid-g1", {"action": "ROLL_DICE"}))
    ranger = gm.board.players[0]
    ranger.dices = (4, 2, 3)

    _run(on_msg("sid-g0", {"action": "SKILL", "energy_dice_index": 0}))
    _run(on_msg("sid-g0", {**_ASSIGN, "move_dice_index": None}))

    assert room.assigned_players == {0}
    assert ranger.range_total == ranger.range + 4
    assert ranger.move_total == ranger.move
    assert all(msg["type"] != "ERROR" for msg in fake_sio.messages_for("sid-g0"))


def test_the_next_level_starts_once_both_players_chose_their_reward(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager
    gm.state = StateEndLvl(gm.board)
    room.serializer.build_full_snapshot(gm, room)  # the new level was sent

    _run(on_msg("sid-g1", {"action": "REWARD_HP"}))
    assert isinstance(gm.state, StateEndLvl)
    assert fake_sio.messages_for("sid-g0")[-1]["changes"]["rewarded_players"] == [1]

    _run(on_msg("sid-g0", {"action": "REWARD_STAT", "attack": 1}))
    assert isinstance(gm.state, StateRollDice)
    assert room.rewarded_players == set()


def test_a_dead_player_comes_back_with_the_heal_reward_only(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager
    dead = gm.board.players[0]
    dead.hp = 0
    gm.state = StateEndLvl(gm.board)

    _run(on_msg("sid-g0", {"action": "REWARD_STAT", "attack": 1}))
    assert fake_sio.messages_for("sid-g0")[-1]["type"] == "ERROR"
    assert room.rewarded_players == set()

    _run(on_msg("sid-g0", {"action": "REWARD_HP"}))
    assert dead.hp == dead.max_hp


def test_the_level_ends_with_the_turn_of_the_player_who_killed_the_last_monster(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    """No monster left: player 2 has nothing to do, the level ends right after player 1."""
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager
    gm.state = StatePlayer(gm.board)
    room.active_player_index = 0
    for monster in gm.board.current_map.monsters:
        monster.hp = 0

    _run(on_msg("sid-g0", {"action": "NEXT_PHASE"}))

    assert isinstance(gm.state, StateEndLvl)
    assert room.active_player_index == 0


def test_the_game_is_over_once_the_monsters_killed_both_players(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    """Two spectators can't play: the server ends the game itself."""
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager
    gm.state = StatePlayer(gm.board)
    room.active_player_index = 1
    gm.board.players[0].hp = 0
    gm.board.players[1].hp = 1
    monster = gm.board.current_map.monsters[0]
    monster.attack, monster.range = 99, 99  # kills player 2 from where it is
    gm.board.players[1].defense_total = 1

    _run(on_msg("sid-g1", {"action": "NEXT_PHASE"}))

    assert all(player.hp <= 0 for player in gm.board.players)
    assert isinstance(gm.state, StateGameOver)
    assert fake_sio.messages_for("sid-g0")[-1]["changes"]["current_state"] == "StateGameOver"

# TODO : faire des tests sur la nouvelle magnière de fonctionenr

def test_player_1_restarts_the_game_for_both(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    old_gm = room.game_manager
    for player in old_gm.board.players:
        player.hp = 0
    old_gm.state = StateGameOver(old_gm.board)
    fake_sio.clear_emitted()

    _run(on_msg("sid-g1", {"action": "RESTART"}))
    assert room.game_manager is old_gm  # only player 1 chooses
    assert fake_sio.messages_for("sid-g1")[-1]["type"] == "ERROR"

    _run(on_msg("sid-g0", {"action": "RESTART"}))

    gm = room.game_manager
    assert gm is not old_gm
    assert isinstance(gm.state, StateRollDice)
    assert all(player.hp == player.max_hp for player in gm.board.players)
    for sid in ("sid-g0", "sid-g1"):
        full = fake_sio.messages_for(sid)[-1] if sid == "sid-g1" else fake_sio.messages_for(sid)[-2]
        assert full["type"] == "FULL_STATE"
        assert full["state"]["round"] == 1
        assert full["state"]["level"] == 0


def test_a_game_still_played_is_not_restarted(
    sio_env: tuple[FakeSocketIOServer, LobbyManager, RoomManager],
) -> None:
    fake_sio, _, _ = sio_env
    on_msg = fake_sio.handlers["client_message"]
    room = _coop_room(sio_env)
    gm = room.game_manager

    _run(on_msg("sid-g0", {"action": "RESTART"}))

    assert room.game_manager is gm
