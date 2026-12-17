"""The New Game screen, described by nodes: the rows of the players, the file dialog and the co-op lobby."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pygame
import pytest
from fakes.FakeLobbyService import FakeLobbyService
from ocd_app.services.FileDialogService import FileDialogService
from ocd_app.services.RedrawCheck import click, key, make_view
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.view_models.NewGameViewModel import (
    Difficulty,
    NewGameConfig,
    NewGameMessage,
    NewGameNotice,
    NewGameViewModel,
)
from ocd_app.views.HomeView import HomeView
from ocd_app.views.NewGameView import NewGameView
from pygame.surface import Surface


def test_multiplayer_guest_builds_personalized_board_from_ready_event() -> None:
    view_model = NewGameViewModel(player_count=2, navigation_manager=MagicMock())
    view_model.difficulty.value = Difficulty.PERSONALIZED
    custom_map_data = {"grids": [{"tiles": [], "monster": {}}]}
    grids = [MagicMock()]
    board = MagicMock()

    with (
        patch("ocd_app.view_models.NewGameViewModel.GridLoader.load_data", return_value=grids) as load_data,
        patch("ocd_app.view_models.NewGameViewModel.Board", return_value=board) as board_factory,
        patch("ocd_app.view_models.NewGameViewModel.RemoteGameLauncher.open") as open_game,
    ):
        view_model.enter_multiplayer_game({"custom_map_data": custom_map_data})

    load_data.assert_called_once_with(custom_map_data)
    board_factory.assert_called_once_with(grids, view_model.build_players(), 0)
    board.createMap.assert_called_once_with(0)
    open_game.assert_called_once_with(view_model.navigation_manager, {"custom_map_data": custom_map_data}, board)


@pytest.fixture
def screen(i18n_service: object) -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode((640, 480))
    yield surface
    pygame.quit()


@pytest.fixture
def jobs(monkeypatch: pytest.MonkeyPatch) -> list[Callable[[], None]]:
    """The requests started in the background, run when the test decides."""
    started: list[Callable[[], None]] = []
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(started.append))
    return started


def make_solo(screen: Surface) -> NewGameView:
    view = make_view(screen, NewGameView)
    assert isinstance(view, NewGameView)
    return view


def buttons(view: NewGameView, label: str) -> list[ButtonNode]:
    """The buttons of the screen with this label, in the order of the screen."""
    return [node for node in view.root.walk() if isinstance(node, ButtonNode) and node.label == label]


def arrows(view: NewGameView, row: int) -> tuple[ButtonNode, ButtonNode]:
    """The previous and next character buttons of a row (the first "<" is the back button)."""
    return buttons(view, "<")[row + 1], buttons(view, ">")[row]


def back_button(view: NewGameView) -> ButtonNode:
    return buttons(view, "<")[0]


def start_button(view: NewGameView) -> ButtonNode:
    return buttons(view, "new_game_start_button")[0]


def difficulty_button(view: NewGameView, difficulty: Difficulty) -> ButtonNode:
    return buttons(view, f"new_game_{difficulty.value}")[0]


# --- solo ------------------------------------------------------------------------


def test_the_arrows_change_the_character_of_the_row(screen: Surface) -> None:
    view = make_solo(screen)
    left, right = arrows(view, 0)

    view.handle_event(click(right.rect.center))
    view.handle_event(click(right.rect.center))
    view.handle_event(click(left.rect.center))

    assert view.view_model.characters == ("Barbarian",)


def test_the_row_of_the_bot_partner_waits_for_its_bot(screen: Surface) -> None:
    view = make_solo(screen)
    partner_arrows = arrows(view, 1)
    assert not any(arrow.visible for arrow in partner_arrows)

    view.handle_event(click(buttons(view, "new_game_add_bot")[0].rect.center))

    assert view.view_model.bot_partner.value
    assert buttons(view, "new_game_remove_bot")
    assert all(arrow.visible for arrow in partner_arrows)
    # The character stays between the arrows, whether they are shown or not.
    assert partner_arrows[0].rect.left == arrows(view, 0)[0].rect.left == NewGameView.ARROWS_LEFT_X


def test_the_bot_can_play_player_1(screen: Surface) -> None:
    view = make_solo(screen)

    view.handle_event(click(buttons(view, "new_game_human")[0].rect.center))

    assert view.view_model.bot.value
    assert buttons(view, "new_game_ai")


def a_map_file() -> Path:
    """A valid map file: the one of the easy difficulty."""
    return NewGameViewModel.resolve_map_path(NewGameConfig((), Difficulty.EASY, None), "onePlayer")


def choose_file(
    view: NewGameView, jobs: list[Callable[[], None]], monkeypatch: pytest.MonkeyPatch, path: Path | None
) -> None:
    """Click the personalized difficulty, and answer the dialog with this file."""
    monkeypatch.setattr(FileDialogService, "choose_json_file", staticmethod(lambda _start: path))
    view.handle_event(click(difficulty_button(view, Difficulty.PERSONALIZED).rect.center))
    jobs[-1]()
    MainThreadExecutor.run_pending()


def test_the_personalized_difficulty_waits_for_its_map_file(
    screen: Surface, jobs: list[Callable[[], None]], monkeypatch: pytest.MonkeyPatch
) -> None:
    castle = a_map_file()
    monkeypatch.setattr(FileDialogService, "choose_json_file", staticmethod(lambda _start: castle))
    view = make_solo(screen)
    vm = view.view_model

    view.handle_event(click(difficulty_button(view, Difficulty.PERSONALIZED).rect.center))
    assert vm.choosing_file.value
    assert not start_button(view).visible  # no map yet
    view.handle_event(click(back_button(view).rect.center))  # the screen waits for the dialog
    assert view.navigation_manager.current_view is view

    jobs[0]()  # the player chooses a file
    MainThreadExecutor.run_pending()

    assert not vm.choosing_file.value
    assert vm.custom_file.value == castle
    assert start_button(view).visible
    assert difficulty_button(view, Difficulty.PERSONALIZED).selected


def test_an_invalid_map_file_is_refused_and_says_why(
    screen: Surface, jobs: list[Callable[[], None]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text('{"grids": [{"tiles": []}]}', encoding="utf-8")
    view = make_solo(screen)
    vm = view.view_model

    choose_file(view, jobs, monkeypatch, broken)

    assert vm.custom_file.value is None
    assert vm.difficulty.value is Difficulty.EASY  # the previous difficulty is back
    assert difficulty_button(view, Difficulty.EASY).selected
    assert start_button(view).visible
    assert vm.message.value.notice is NewGameNotice.INVALID_MAP_FILE
    assert vm.message.value.error


def test_cancelling_the_dialog_brings_the_previous_difficulty_back(
    screen: Surface, jobs: list[Callable[[], None]], monkeypatch: pytest.MonkeyPatch
) -> None:
    view = make_solo(screen)
    view.view_model.choose_difficulty(Difficulty.HARD)

    choose_file(view, jobs, monkeypatch, None)

    assert view.view_model.difficulty.value is Difficulty.HARD


def test_the_party_is_not_told_about_a_refused_personalized_map(
    screen: Surface, party: FakeLobbyService, jobs: list[Callable[[], None]],
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("nope", encoding="utf-8")
    view = make_coop(screen)
    told: list[str] = []
    monkeypatch.setattr(party, "set_difficulty", lambda difficulty, **_: told.append(difficulty))

    choose_file(view, jobs, monkeypatch, broken)

    assert told == []
    assert view.view_model.difficulty.value is Difficulty.EASY


def test_a_valid_map_file_clears_the_previous_error(
    screen: Surface, jobs: list[Callable[[], None]], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    not_json = tmp_path / "not_json.json"
    not_json.write_text("nope", encoding="utf-8")
    view = make_solo(screen)
    choose_file(view, jobs, monkeypatch, not_json)
    assert view.view_model.message.value.notice is NewGameNotice.INVALID_MAP_FILE

    choose_file(view, jobs, monkeypatch, a_map_file())

    assert view.view_model.message.value == NewGameMessage()
    assert view.view_model.custom_file.value == a_map_file()


def test_a_map_the_game_cannot_start_from_is_refused_at_the_start(screen: Surface, tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{}", encoding="utf-8")
    view = make_solo(screen)
    vm = view.view_model
    vm.difficulty.value = Difficulty.PERSONALIZED
    vm.set_custom_file(broken)

    vm.start()

    assert view.navigation_manager.current_view is view
    assert vm.message.value.notice is NewGameNotice.INVALID_MAP_FILE


def test_a_dialog_that_cannot_open_gives_the_screen_back(
    screen: Surface, jobs: list[Callable[[], None]], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(_start: Path | None) -> Path | None:
        raise OSError("no dialog")

    monkeypatch.setattr(FileDialogService, "choose_json_file", staticmethod(fail))
    view = make_solo(screen)

    view.handle_event(click(difficulty_button(view, Difficulty.PERSONALIZED).rect.center))
    jobs[0]()
    MainThreadExecutor.run_pending()

    assert not view.view_model.choosing_file.value
    assert view.view_model.message.value == NewGameMessage(NewGameNotice.FILE_DIALOG_FAILED)
    assert "no dialog" in caplog.text


def test_escape_goes_back_to_the_main_menu(screen: Surface) -> None:
    view = make_solo(screen)

    view.handle_event(key(pygame.K_ESCAPE))

    assert isinstance(view.navigation_manager.current_view, HomeView)


# --- co-op: the lobby is followed, the launch runs in the background ---------------------------


@pytest.fixture
def party(monkeypatch: pytest.MonkeyPatch) -> FakeLobbyService:
    """testplayer (the player of the tests) leads a party with bob."""
    service = FakeLobbyService("testplayer", "bob")
    monkeypatch.setattr(IPartyService, "_instance", service)
    return service


def make_coop(screen: Surface) -> NewGameView:
    view = make_view(screen, lambda screen, manager: NewGameView(screen, manager, player_count=2))
    assert isinstance(view, NewGameView)
    return view


def test_the_class_chosen_by_the_partner_is_shown(screen: Surface, party: FakeLobbyService) -> None:
    view = make_coop(screen)
    knight = view.view_model.CHARACTERS[-1]

    party.party = {**party.party, "selected_classes": {"bob": knight}}  # a lobby message

    assert view.view_model.characters[1] == knight


def test_each_player_only_changes_their_own_row(screen: Surface, party: FakeLobbyService) -> None:
    view = make_coop(screen)

    assert all(arrow.visible for arrow in arrows(view, 0))
    assert not any(arrow.visible for arrow in arrows(view, 1))
    view.view_model.choose_character(1, 1)

    assert view.view_model.characters == ("PlayerBase", "PlayerBase")


def test_the_screen_closes_when_the_other_player_leaves_the_party(screen: Surface, party: FakeLobbyService) -> None:
    party.party = {**party.party, "leader": "bob", "members": ["bob", "testplayer"]}
    view = make_coop(screen)
    assert view.navigation_manager.current_view is view

    party.party = {"leader": "testplayer", "members": ["testplayer"]}  # the leader left: a party of one

    assert isinstance(view.navigation_manager.current_view, HomeView)


def test_only_the_leader_chooses_the_difficulty(screen: Surface, party: FakeLobbyService) -> None:
    party.party = {**party.party, "leader": "bob", "members": ["bob", "testplayer"]}
    view = make_coop(screen)

    assert not difficulty_button(view, Difficulty.HARD).enabled
    view.view_model.choose_difficulty(Difficulty.HARD)

    assert view.view_model.difficulty.value is Difficulty.EASY


def test_the_guest_is_told_the_map_comes_from_the_leader(screen: Surface, party: FakeLobbyService) -> None:
    party.party = {**party.party, "leader": "bob", "members": ["bob", "testplayer"]}
    view = make_coop(screen)

    assert view.view_model.map_from_leader.value
    assert view._file_text() == "new_game_map: new_game_map_from_leader"


def test_what_the_lobby_already_says_is_shown_at_once(screen: Surface, party: FakeLobbyService) -> None:
    party.party = {**party.party, "difficulty": Difficulty.HARD.name}

    view = make_coop(screen)

    assert view.view_model.difficulty.value is Difficulty.HARD
    assert difficulty_button(view, Difficulty.HARD).selected


def test_the_guest_waits_for_the_leader(screen: Surface, party: FakeLobbyService) -> None:
    party.party = {**party.party, "leader": "bob", "members": ["bob", "testplayer"]}

    view = make_coop(screen)

    assert not start_button(view).visible
    assert view.view_model.my_slot.value == 1
    assert view.view_model.message.value == NewGameMessage(NewGameNotice.WAITING_FOR_LEADER)


def test_both_players_enter_the_game_once_it_is_ready(
    screen: Surface, party: FakeLobbyService, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered: list[dict[str, object]] = []
    monkeypatch.setattr(NewGameViewModel, "enter_multiplayer_game", lambda self, event: entered.append(event))
    make_coop(screen)

    party.game_ready_event = {"room_id": "r1"}

    assert entered == [{"room_id": "r1"}]
    assert party.game_ready_event is None


def test_a_refused_launch_logs_why_and_lets_the_leader_try_again(
    screen: Surface, party: FakeLobbyService, jobs: list[Callable[[], None]], caplog: pytest.LogCaptureFixture
) -> None:
    view = make_coop(screen)
    vm = view.view_model
    party.refuse_launch = True

    view.handle_event(click(start_button(view).rect.center))
    assert vm.launching.value  # the game server is asked
    jobs[0]()
    MainThreadExecutor.run_pending()

    assert not vm.launching.value
    assert vm.message.value == NewGameMessage(NewGameNotice.CREATION_ERROR)
    assert "refused" in caplog.text


def test_the_reason_of_the_game_server_is_logged(
    screen: Surface,
    party: FakeLobbyService,
    jobs: list[Callable[[], None]],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def refuse() -> None:
        request = httpx.Request("POST", "http://server/api/rooms/")
        httpx.Response(404, json={"detail": "unknown party"}, request=request).raise_for_status()

    monkeypatch.setattr(party, "launch_game", refuse)
    view = make_coop(screen)

    view.view_model.start()
    jobs[0]()
    MainThreadExecutor.run_pending()

    assert view.view_model.message.value == NewGameMessage(NewGameNotice.CREATION_ERROR)
    assert "404" in caplog.text
    assert "unknown party" in caplog.text


def test_a_map_for_one_player_is_refused_in_coop(
    screen: Surface, party: FakeLobbyService, jobs: list[Callable[[], None]], monkeypatch: pytest.MonkeyPatch
) -> None:
    view = make_coop(screen)

    choose_file(view, jobs, monkeypatch, a_map_file())

    assert view.view_model.message.value == NewGameMessage(NewGameNotice.INVALID_MAP_FILE)
    assert view.view_model.custom_file.value is None
    assert view.view_model.difficulty.value is Difficulty.EASY


def test_a_map_for_two_players_is_accepted_in_coop(
    screen: Surface, party: FakeLobbyService, jobs: list[Callable[[], None]], monkeypatch: pytest.MonkeyPatch
) -> None:
    castle = NewGameViewModel.resolve_map_path(NewGameConfig((), Difficulty.EASY, None), "twoPlayer")
    view = make_coop(screen)

    choose_file(view, jobs, monkeypatch, castle)

    assert view.view_model.message.value == NewGameMessage()
    assert view.view_model.custom_file.value == castle


def test_a_replaced_screen_no_longer_follows_the_lobby(
    screen: Surface, party: FakeLobbyService, jobs: list[Callable[[], None]]
) -> None:
    view = make_coop(screen)
    view.view_model.start()

    view.dispose()
    jobs[0]()
    MainThreadExecutor.run_pending()

    assert party.party_state.subscriber_count == 0
    assert party.game_ready.subscriber_count == 0
    assert view.view_model.launching.value  # the late answer is ignored
