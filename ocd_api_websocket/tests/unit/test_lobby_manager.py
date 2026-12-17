import asyncio
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from ocd_api_websocket.realtime.lobby_manager import (
    DifficultyMode,
    LaunchMode,
    LobbyManager,
    Party,
)


class TestLobbyManager:
    @pytest.fixture(autouse=True)
    def mock_player_types(self) -> Any:
        with patch(
            "ocd_api_websocket.realtime.lobby_manager.PlayerFactory.available_types",
            return_value=["Warrior", "Witch", "Ranger", "PlayerBase"],
        ):
            yield

    def test_available_classes_include_player_base(self) -> None:
        assert LobbyManager.available_classes() == ["Warrior", "Witch", "Ranger", "PlayerBase"]

    def test_party_can_start(self) -> None:
        party = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice", "Bob"],
            selected_classes={"Alice": "Warrior", "Bob": None},
        )
        assert party.can_start() is False

        party.selected_classes["Bob"] = "Witch"
        assert party.can_start() is True

        party.difficulty = DifficultyMode.PERSONALIZED
        assert party.can_start() is False

        party.custom_map_data = {"grid": []}
        assert party.can_start() is True

        party.launch_mode = LaunchMode.LOAD
        assert party.can_start() is False

        party.save_data = {"state": {}}
        assert party.can_start() is True

    def test_connect_search_and_disconnect(self) -> None:
        async def run() -> None:
            lobby = LobbyManager()
            emit_mock = AsyncMock()
            lobby.set_emitter(emit_mock)

            party_a = await lobby.connect("Alice", "sid-alice")
            await lobby.connect("Bob", "sid-bob")

            assert lobby.online_players["Alice"] == "sid-alice"
            assert party_a.leader == "Alice"
            assert party_a.selected_classes == {"Alice": "Warrior"}
            assert lobby.search_online("al", exclude="Bob") == ["Alice"]
            assert lobby.search_online("al", exclude="Alice") == []

            # Invite & accept
            invite = await lobby.send_invite("Alice", "Bob")
            party = await lobby.accept_invite(invite.invite_id, "Bob")
            assert party.members == ["Alice", "Bob"]
            assert party.selected_classes["Bob"] == "Witch"

            # Disconnect Alice -> Bob retrouve une party solo et reçoit PARTY_UPDATED
            await lobby.disconnect("Alice")
            assert "Alice" not in lobby.online_players
            bob_party = lobby.get_party_by_player("Bob")
            assert bob_party is not None
            assert bob_party.members == ["Bob"]
            assert bob_party.leader == "Bob"
            assert emit_mock.await_count >= 2

        asyncio.run(run())

    def test_leaving_a_party_puts_both_members_in_separate_solo_parties(self) -> None:
        async def run() -> None:
            lobby = LobbyManager()
            emit_mock = AsyncMock()
            lobby.set_emitter(emit_mock)
            await lobby.connect("Alice", "sid-alice")
            await lobby.connect("Bob", "sid-bob")
            invite = await lobby.send_invite("Alice", "Bob")
            party = await lobby.accept_invite(invite.invite_id, "Bob")

            await lobby.leave_party("Bob")

            alice_party = lobby.get_party_by_player("Alice")
            bob_party = lobby.get_party_by_player("Bob")
            assert alice_party is not None and alice_party.members == ["Alice"]
            assert bob_party is not None and bob_party.members == ["Bob"]
            assert alice_party is not bob_party
            assert party.party_id not in lobby.parties
            assert emit_mock.await_count == 5
            assert emit_mock.await_args_list[-2].args[0] == "sid-alice"
            assert emit_mock.await_args_list[-2].args[1]["party"]["members"] == ["Alice"]
            assert emit_mock.await_args_list[-1].args[0] == "sid-bob"
            assert emit_mock.await_args_list[-1].args[1]["party"]["members"] == ["Bob"]

        asyncio.run(run())

    def test_a_solo_player_cannot_leave_a_party(self) -> None:
        async def run() -> None:
            lobby = LobbyManager()
            await lobby.connect("Alice", "sid-alice")

            with pytest.raises(ValueError, match="NOT_IN_PARTY"):
                await lobby.leave_party("Alice")

        asyncio.run(run())

    def test_a_player_coming_back_on_a_new_socket_keeps_the_party(self) -> None:
        async def run() -> None:
            lobby = LobbyManager()
            lobby.set_emitter(AsyncMock())
            await lobby.connect("Alice", "sid-alice")
            await lobby.connect("Bob", "sid-bob")
            invite = await lobby.send_invite("Alice", "Bob")
            await lobby.accept_invite(invite.invite_id, "Bob")

            # Bob's connection is cut: the new socket arrives before the end of the old one.
            party = await lobby.connect("Bob", "sid-bob-2")
            await lobby.disconnect_by_sid("sid-bob")

            assert party.members == ["Alice", "Bob"]
            assert lobby.online_players["Bob"] == "sid-bob-2"
            bob_party = lobby.get_party_by_player("Bob")
            assert bob_party is not None and bob_party.members == ["Alice", "Bob"]

            # The current socket closed: Bob leaves for real.
            await lobby.disconnect_by_sid("sid-bob-2")
            assert "Bob" not in lobby.online_players
            alice_party = lobby.get_party_by_player("Alice")
            assert alice_party is not None and alice_party.members == ["Alice"]

        asyncio.run(run())

    def test_invite_errors_and_decline(self) -> None:
        async def run() -> None:
            lobby = LobbyManager()
            emit_mock = AsyncMock()
            lobby.set_emitter(emit_mock)

            await lobby.connect("Alice", "sid-alice")
            await lobby.connect("Bob", "sid-bob")
            await lobby.connect("Charlie", "sid-charlie")

            with pytest.raises(ValueError, match="CANNOT_INVITE_SELF"):
                await lobby.send_invite("Alice", "Alice")

            with pytest.raises(ValueError, match="PLAYER_OFFLINE"):
                await lobby.send_invite("Alice", "Ghost")

            inv_decline = await lobby.send_invite("Alice", "Bob")
            await lobby.decline_invite(inv_decline.invite_id, "Bob")
            emit_mock.assert_awaited_with("sid-alice", {
                "type": "INVITE_DECLINED",
                "invite_id": inv_decline.invite_id,
                "by": "Bob",
            })

            # Accept puis vérification PARTY_FULL
            inv_ok = await lobby.send_invite("Alice", "Bob")
            await lobby.accept_invite(inv_ok.invite_id, "Bob")

            with pytest.raises(ValueError, match="PARTY_FULL"):
                await lobby.send_invite("Alice", "Charlie")

            with pytest.raises(ValueError, match="expirée ou invalide"):
                await lobby.accept_invite("bad_id", "Charlie")

        asyncio.run(run())

    def test_lobby_configuration_new_game_and_load(self) -> None:
        async def run() -> None:
            lobby = LobbyManager()
            emit_mock = AsyncMock()
            lobby.set_emitter(emit_mock)

            await lobby.connect("Alice", "sid-alice")
            await lobby.connect("Bob", "sid-bob")
            inv = await lobby.send_invite("Alice", "Bob")
            await lobby.accept_invite(inv.invite_id, "Bob")

            # Sélection de classe & difficulté
            party = await lobby.select_class("Bob", "Ranger")
            assert party.selected_classes["Bob"] == "Ranger"

            with pytest.raises(ValueError, match="inconnue"):
                await lobby.select_class("Alice", "Paladin")

            party = await lobby.set_difficulty("Alice", DifficultyMode.HARD)
            assert party.difficulty == DifficultyMode.HARD

            with pytest.raises(ValueError, match="carte personnalisée"):
                await lobby.set_difficulty("Alice", "PERSONALIZED")

            party = await lobby.set_difficulty("Alice", "PERSONALIZED", custom_map_data={"w": 5})
            assert party.custom_map_data == {"w": 5}

            # Passage en mode LOAD (seul le chef peut)
            with pytest.raises(ValueError, match="chef d'équipe"):
                await lobby.set_launch_mode("Bob", "load", save_id="s1", save_data={"player_pseudos": ["Alice"]})

            save_payload = {
                "player_pseudos": ["Alice", "OldPartner"],
                "players": [{"name": "Witch"}, {"name": "Barbarian"}],
            }
            party = await lobby.set_launch_mode("Alice", LaunchMode.LOAD, save_id="s1", save_data=save_payload)
            assert party.launch_mode == LaunchMode.LOAD
            assert party.in_setup is True
            assert party.selected_classes == {"Alice": "Witch", "Bob": "Barbarian"}

            # Impossible de changer classe ou difficulté en mode LOAD
            with pytest.raises(ValueError, match="chargement de sauvegarde"):
                await lobby.select_class("Alice", "Warrior")
            with pytest.raises(ValueError, match="chargement de sauvegarde"):
                await lobby.set_difficulty("Alice", DifficultyMode.EASY)

        asyncio.run(run())