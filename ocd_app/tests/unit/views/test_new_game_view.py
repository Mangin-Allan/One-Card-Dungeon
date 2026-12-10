import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Callable, Iterator
from unittest.mock import MagicMock, patch

import pygame
import pytest
from fakes.FakeLobbyService import FakeLobbyService
from ocd_app.services.RedrawCheck import make_view
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.shared.Tasks import Tasks
from ocd_app.view_models.NewGameViewModel import Difficulty, NewGameViewModel
from ocd_app.views.NewGameView import NewGameView
from pygame.surface import Surface


def test_multiplayer_guest_builds_personalized_board_from_ready_event() -> None:
    view = NewGameView.__new__(NewGameView)
    view.view_model = NewGameViewModel(player_count=2)
    view.view_model.select_difficulty(Difficulty.PERSONALIZED)
    view.navigation_manager = MagicMock()
    custom_map_data = {"grids": [{"tiles": [], "monster": {}}]}
    grids = [MagicMock()]
    board = MagicMock()

    with (
        patch("ocd_app.views.NewGameView.GridLoader.load_data", return_value=grids) as load_data,
        patch("ocd_app.views.NewGameView.Board", return_value=board) as board_factory,
        patch("ocd_app.views.NewGameView.RemoteGameLauncher.open") as open_game,
    ):
        view._enter_multiplayer_game({"custom_map_data": custom_map_data})

    load_data.assert_called_once_with(custom_map_data)
    board_factory.assert_called_once_with(grids, view.view_model.build_players(), 0)
    board.createMap.assert_called_once_with(0)
    open_game.assert_called_once_with(view.navigation_manager, {"custom_map_data": custom_map_data}, board)


# --- co-op: the lobby is followed, the launch runs in the background ---------------------------


@pytest.fixture
def screen(i18n_service: object) -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode((640, 480))
    yield surface
    pygame.quit()


@pytest.fixture
def party(monkeypatch: pytest.MonkeyPatch) -> FakeLobbyService:
    """testplayer (the player of the tests) leads a party with bob."""
    service = FakeLobbyService("testplayer", "bob")
    monkeypatch.setattr(IPartyService, "_instance", service)
    return service


@pytest.fixture
def jobs(monkeypatch: pytest.MonkeyPatch) -> list[Callable[[], None]]:
    """The requests started in the background, run when the test decides."""
    started: list[Callable[[], None]] = []
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(started.append))
    return started


def make_coop(screen: Surface) -> NewGameView:
    view = make_view(screen, lambda screen, manager: NewGameView(screen, manager, player_count=2))
    assert isinstance(view, NewGameView)
    return view


def test_the_class_chosen_by_the_partner_is_shown(screen: Surface, party: FakeLobbyService) -> None:
    view = make_coop(screen)
    knight = view.view_model.CHARACTERS[-1]

    party.party = {**party.party, "selected_classes": {"bob": knight}}  # a lobby message

    assert view.view_model.characters[1] == knight


def test_what_the_lobby_already_says_is_shown_at_the_first_frame(
    screen: Surface, party: FakeLobbyService
) -> None:
    party.party = {**party.party, "difficulty": Difficulty.HARD.name}

    view = make_coop(screen)
    assert view.view_model.difficulty is not Difficulty.HARD  # not while the screen is built

    MainThreadExecutor.run_pending()
    assert view.view_model.difficulty is Difficulty.HARD


def test_both_players_enter_the_game_once_it_is_ready(
    screen: Surface, party: FakeLobbyService, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered: list[dict[str, object]] = []
    monkeypatch.setattr(NewGameView, "_enter_multiplayer_game", lambda self, event: entered.append(event))
    make_coop(screen)

    party.game_ready_event = {"room_id": "r1"}

    assert entered == [{"room_id": "r1"}]
    assert party.game_ready_event is None


def test_a_refused_launch_says_why_and_lets_the_leader_try_again(
    screen: Surface, party: FakeLobbyService, jobs: list[Callable[[], None]]
) -> None:
    view = make_coop(screen)
    party.refuse_launch = True

    view._start()
    assert view._loading is not None  # the game server is asked
    jobs[0]()
    MainThreadExecutor.run_pending()

    assert view._loading is None
    assert view.message.endswith(": refused")


def test_a_replaced_screen_no_longer_follows_the_lobby(
    screen: Surface, party: FakeLobbyService, jobs: list[Callable[[], None]]
) -> None:
    view = make_coop(screen)
    view._start()

    view.dispose()
    jobs[0]()
    MainThreadExecutor.run_pending()

    assert party.party_state.subscriber_count == 0
    assert party.game_ready.subscriber_count == 0
    assert view._loading is not None  # the late answer is ignored
