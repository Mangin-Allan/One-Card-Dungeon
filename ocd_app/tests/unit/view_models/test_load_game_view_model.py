import json
from pathlib import Path
from unittest.mock import Mock

import ocd_app.view_models.LoadGameViewModel as load_game_module
import pytest
from fakes.FakeLobbyService import FakeLobbyService
from fakes.FakeSaveService import FakeSaveService
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.services.LocalCoopGameManagerService import LocalCoopGameManagerService
from ocd_app.services.SaveSummary import SaveSummary
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.view_models.LoadGameViewModel import (
    LoadGameAction,
    LoadGameMessage,
    LoadGameViewModel,
)
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory

GRID_PATH = Path(__file__).resolve().parents[4] / "ocd_lib" / "tests" / "unit" / "loader" / "grid.json"
TWO_PLAYER_MAP = (
    Path(__file__).resolve().parents[4]
    / "ocd_lib" / "src" / "ocd_lib" / "loaders" / "difficultyLevel" / "twoPlayer" / "DifficultyMapEasy.json"
)


def make_saves(service: FakeSaveService, count: int) -> list[SaveSummary]:
    """Add count saves; the list is returned newest first, like the screen shows it."""
    for index in range(count):
        service.add(f"game_{index}")
    return service.list_saves()


def make_view_model(service: FakeSaveService, visible_rows: int = 1) -> LoadGameViewModel:
    return LoadGameViewModel(Mock(), visible_rows=visible_rows, save_service=service)


def test_initial_state_lists_the_saves_newest_first(save_service: FakeSaveService) -> None:
    older = save_service.add("older")
    newer = save_service.add("newer")

    view_model = make_view_model(save_service, visible_rows=2)

    assert view_model.saved_files == [newer, older]
    assert view_model.visible_rows == 2
    assert view_model.scroll_offset == 0
    assert view_model.hovered_row == -1


def test_the_shared_save_service_is_used_by_default(save_service: FakeSaveService) -> None:
    assert LoadGameViewModel(Mock()).save_service is save_service


def test_no_saves_or_an_unreachable_api_starts_with_an_empty_list(save_service: FakeSaveService) -> None:
    save_service.add("game")
    save_service.fail = True

    view_model = make_view_model(save_service)

    assert view_model.saved_files == []
    assert view_model.max_scroll == 0


def test_visible_rows_and_scroll_are_clamped(save_service: FakeSaveService) -> None:
    make_saves(save_service, 3)
    view_model = make_view_model(save_service, visible_rows=2)

    assert view_model.max_scroll == 1
    assert not view_model.move_scroll(-1)
    assert view_model.move_scroll(1)
    assert view_model.scroll_offset == 1
    assert view_model.hovered_row == -1
    assert not view_model.move_scroll(1)

    view_model.set_visible_rows(10)
    assert view_model.visible_rows == 10
    assert view_model.scroll_offset == 0
    view_model.set_visible_rows(0)
    assert view_model.visible_rows == 1


@pytest.mark.parametrize(
    ("ratio", "expected_offset"),
    [(0.0, 0), (0.5, 1), (1.0, 2), (-1.0, 0), (2.0, 2)],
)
def test_set_scroll_from_ratio_clamps_ratio(
    save_service: FakeSaveService, ratio: float, expected_offset: int
) -> None:
    make_saves(save_service, 3)
    view_model = make_view_model(save_service, visible_rows=1)

    changed = view_model.set_scroll_from_ratio(ratio)

    assert changed is (expected_offset != 0)
    assert view_model.scroll_offset == expected_offset


def test_update_hover_accepts_only_visible_rows(save_service: FakeSaveService) -> None:
    make_saves(save_service, 3)
    view_model = make_view_model(save_service, visible_rows=2)

    assert view_model.update_hover(1)
    assert view_model.hovered_row == 1
    assert not view_model.update_hover(1)
    assert view_model.update_hover(2)
    assert view_model.hovered_row == -1

    view_model.move_scroll(1)
    assert view_model.update_hover(0)
    assert view_model.hovered_row == 0


def test_save_at_row_returns_save_from_current_page(save_service: FakeSaveService) -> None:
    make_saves(save_service, 3)
    view_model = make_view_model(save_service, visible_rows=2)
    view_model.move_scroll(1)

    assert view_model.save_at_row(0) == view_model.saved_files[1]
    assert view_model.save_at_row(1) == view_model.saved_files[2]
    assert view_model.save_at_row(-1) is None
    assert view_model.save_at_row(2) is None


def test_load_party_opens_the_saved_game(
    monkeypatch: pytest.MonkeyPatch, save_service: FakeSaveService
) -> None:
    game = LibGameManagerService.new_game(str(GRID_PATH), [PlayerFactory.create_default("PlayerBase")], "game_3f9a1c2e")
    save = save_service.add("game_3f9a1c2e", game.serialise())
    view_model = make_view_model(save_service)
    game_view = Mock()
    monkeypatch.setattr(load_game_module, "GameView", game_view)

    action = view_model.load_party(save)
    open_game = view_model.navigation_manager.goto.call_args.args[0]
    open_game("screen", "manager")

    assert action is LoadGameAction.NONE
    screen, manager, game_manager = game_view.call_args.args
    assert (screen, manager) == ("screen", "manager")
    assert game_manager.board().players[0].name == "PlayerBase"
    assert game_manager.game_id() == "game_3f9a1c2e"
    assert game_manager.save_id == save.id


def test_a_crash_copy_opens_the_game_where_it_crashed_and_goes_on_with_its_save(
    monkeypatch: pytest.MonkeyPatch, save_service: FakeSaveService
) -> None:
    game = LibGameManagerService.new_game(str(GRID_PATH), [PlayerFactory.create_default("PlayerBase")], "game_3f9a1c2e")
    base = save_service.add("game_3f9a1c2e", game.serialise())
    crash_id = save_service.save_crash(None, base.id, "game_3f9a1c2e", game.serialise())
    assert crash_id is not None
    view_model = make_view_model(save_service)
    game_view = Mock()
    monkeypatch.setattr(load_game_module, "GameView", game_view)

    view_model.load_party(save_service.saves[crash_id][0])
    view_model.navigation_manager.goto.call_args.args[0]("screen", "manager")

    game_manager = game_view.call_args.args[2]
    # Saved in the save it comes from; its autosave goes on in the same crash copy.
    assert game_manager.save_id == base.id
    assert game_manager.crash_id == crash_id



def test_a_game_with_a_bot_partner_opens_again_with_its_bot(
    monkeypatch: pytest.MonkeyPatch, save_service: FakeSaveService
) -> None:
    players = [PlayerFactory.create_default("PlayerBase"), PlayerFactory.create_default("Ranger")]
    partner = BotPlayer(Genome.for_duo_player("Ranger", 1), player=1)
    game = LocalCoopGameManagerService.start(str(TWO_PLAYER_MAP), players, "game_bot_3f9a1c2e", partner)
    save = save_service.add("game_bot_3f9a1c2e", game.serialise())
    view_model = make_view_model(save_service)
    game_view = Mock()
    monkeypatch.setattr(load_game_module, "GameView", game_view)

    view_model.load_party(save)
    view_model.navigation_manager.goto.call_args.args[0]("screen", "manager")

    game_manager = game_view.call_args.args[2]
    assert game_manager.has_partner_bot
    assert game_manager.partner.player == 1
    assert game_manager.partner.planner.genome == Genome.for_duo_player("Ranger", 1)
    assert game_manager.game_id() == "game_bot_3f9a1c2e"
    assert game_manager.save_id == save.id


def test_a_game_with_a_bot_partner_without_its_player_2_is_unreadable(save_service: FakeSaveService) -> None:
    game = LibGameManagerService.new_game(str(GRID_PATH), [PlayerFactory.create_default("PlayerBase")], "game_bot_3f9a1c2e")
    save = save_service.add("game_bot_3f9a1c2e", game.serialise())
    view_model = make_view_model(save_service)

    assert view_model.load_party(save) is LoadGameAction.INVALID_SAVE
    assert view_model.message is LoadGameMessage.SAVE_UNREADABLE
    view_model.navigation_manager.goto.assert_not_called()

@pytest.mark.parametrize("data", ["", "not json", "{}"])
def test_load_party_stays_on_the_screen_when_the_save_is_unreadable(
    save_service: FakeSaveService, data: str
) -> None:
    save = save_service.add("save", data)
    view_model = make_view_model(save_service)

    action = view_model.load_party(save)

    view_model.navigation_manager.goto.assert_not_called()
    assert action is LoadGameAction.INVALID_SAVE


def test_load_party_stays_on_the_screen_when_the_api_fails(save_service: FakeSaveService) -> None:
    save = save_service.add("save")
    view_model = make_view_model(save_service)
    save_service.fail = True

    assert view_model.load_party(save) is LoadGameAction.INVALID_SAVE


def test_back_returns_back_action(save_service: FakeSaveService) -> None:
    assert make_view_model(save_service).back() is LoadGameAction.BACK


def test_asking_to_delete_a_save_deletes_nothing_yet(save_service: FakeSaveService) -> None:
    (save,) = make_saves(save_service, 1)
    view_model = make_view_model(save_service)

    view_model.ask_delete(save)

    assert view_model.pending_delete == save
    assert save_service.deleted == []


def test_cancelling_the_deletion_keeps_the_save(save_service: FakeSaveService) -> None:
    (save,) = make_saves(save_service, 1)
    view_model = make_view_model(save_service)
    view_model.ask_delete(save)

    view_model.cancel_delete()

    assert view_model.pending_delete is None
    assert save_service.deleted == []
    assert view_model.saved_files == [save]


def test_confirming_the_deletion_deletes_the_save_and_its_row(save_service: FakeSaveService) -> None:
    first, second = make_saves(save_service, 2)
    view_model = make_view_model(save_service)
    view_model.ask_delete(first)

    view_model.confirm_delete()

    assert view_model.pending_delete is None
    assert save_service.deleted == [first.id]
    assert view_model.saved_files == [second]


def test_deleting_the_last_save_of_the_list_scrolls_back(save_service: FakeSaveService) -> None:
    saves = make_saves(save_service, 5)
    view_model = make_view_model(save_service, visible_rows=4)
    view_model.move_scroll(1)
    view_model.ask_delete(saves[-1])

    view_model.confirm_delete()

    assert view_model.scroll_offset == 0


def test_a_save_already_gone_is_still_removed_from_the_list(save_service: FakeSaveService) -> None:
    (save,) = make_saves(save_service, 1)
    view_model = make_view_model(save_service)
    save_service.saves.clear()
    view_model.ask_delete(save)

    view_model.confirm_delete()

    assert view_model.saved_files == []


# --- loading a game with the party -----------------------------------------------


@pytest.fixture
def lobby(monkeypatch: pytest.MonkeyPatch) -> FakeLobbyService:
    """testplayer leads a party with bob."""
    IAuthService.instance().session.partner = "bob"
    service = FakeLobbyService("testplayer", "bob")
    monkeypatch.setattr(IPartyService, "_instance", service)
    return service


@pytest.fixture
def launcher(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Joins the game of the game server, replaced so no server is needed."""
    launcher = Mock()
    monkeypatch.setattr(load_game_module, "RemoteGameLauncher", launcher)
    return launcher


def party_save(service: FakeSaveService) -> SaveSummary:
    game = LibGameManagerService.new_game(
        str(TWO_PLAYER_MAP),
        [PlayerFactory.create_default("PlayerBase"), PlayerFactory.create_default("PlayerBase")],
        "room_1",
    )
    service.players = ("testplayer", "bob")
    return service.add("room_1", game.serialise())


def ready_event(save_data: object) -> dict[str, object]:
    return {"type": "GAME_READY", "room_id": "r2", "player_index": 0, "save_data": save_data}


def test_the_leader_sends_the_save_to_the_game_server(save_service: FakeSaveService, lobby: FakeLobbyService) -> None:
    save = party_save(save_service)
    view_model = make_view_model(save_service)

    assert view_model.load_party(save) is LoadGameAction.WAITING

    ((mode, save_id, data),) = lobby.launch_modes
    assert (mode, save_id) == ("load", str(save.id))
    assert data == json.loads(save_service.saves[save.id][1])
    view_model.navigation_manager.goto.assert_not_called()


def test_the_game_is_launched_once_the_game_server_has_the_save(
    save_service: FakeSaveService, lobby: FakeLobbyService
) -> None:
    save = party_save(save_service)
    view_model = make_view_model(save_service)
    view_model.load_party(save)
    assert view_model.update() is False
    assert lobby.launched == 0

    lobby.party.update(save_id=str(save.id), can_start=True)
    view_model.update()
    view_model.update()

    assert lobby.launched == 1


def test_the_leader_joins_the_loaded_game_and_keeps_its_save(
    save_service: FakeSaveService, lobby: FakeLobbyService, launcher: Mock
) -> None:
    save = party_save(save_service)
    view_model = make_view_model(save_service)
    view_model.load_party(save)
    lobby.party.update(save_id=str(save.id), can_start=True)
    view_model.update()
    event = ready_event({"level": 0})
    lobby.game_ready_event = event

    assert view_model.update() is True

    launcher.open_saved_game.assert_called_once_with(view_model.navigation_manager, event, save.id, None)
    assert lobby.game_ready_event is None


def test_the_crash_copy_of_a_party_game_goes_on_with_its_save_and_its_copy(
    save_service: FakeSaveService, lobby: FakeLobbyService, launcher: Mock
) -> None:
    base = party_save(save_service)
    crash_id = save_service.save_crash(None, base.id, "room_1", save_service.saves[base.id][1])
    assert crash_id is not None
    crash = save_service.saves[crash_id][0]
    view_model = make_view_model(save_service)
    view_model.load_party(crash)
    lobby.party.update(save_id=str(crash.id), can_start=True)
    view_model.update()
    event = ready_event({"level": 0})
    lobby.game_ready_event = event

    view_model.update()

    launcher.open_saved_game.assert_called_once_with(view_model.navigation_manager, event, base.id, crash.id)


def test_an_unreadable_game_of_the_game_server_is_told(
    save_service: FakeSaveService, lobby: FakeLobbyService, launcher: Mock
) -> None:
    launcher.open_saved_game.return_value = False
    view_model = make_view_model(save_service)
    lobby.game_ready_event = ready_event(None)

    assert view_model.update() is True
    assert view_model.message is LoadGameMessage.SAVE_UNREADABLE


def test_a_save_of_another_party_is_refused(save_service: FakeSaveService, lobby: FakeLobbyService) -> None:
    save_service.players = ("testplayer", "carol")
    save = save_service.add("room_1")
    view_model = make_view_model(save_service)

    assert view_model.load_party(save) is LoadGameAction.REFUSED
    assert view_model.message is LoadGameMessage.SAVE_WITH_DIFFERENT_PLAYERS
    assert lobby.launch_modes == []


def test_a_refused_launch_is_told_to_the_party(save_service: FakeSaveService, lobby: FakeLobbyService) -> None:
    save = party_save(save_service)
    view_model = make_view_model(save_service)
    view_model.load_party(save)
    lobby.refuse_launch = True
    lobby.party.update(save_id=str(save.id), can_start=True)

    assert view_model.update() is True
    assert view_model.message is LoadGameMessage.SERVER_REFUSED_SAVE
