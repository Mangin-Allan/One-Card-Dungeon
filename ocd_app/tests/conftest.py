"""Shared setup of the app tests."""

import pytest
from fakes.FakeSaveService import FakeSaveService
from fakes.FakeGameScoreService import FakeGameScoreService
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.IAuthService import IAuthService
from ocd_app.services.IGameScoreService import IGameScoreService
from ocd_app.services.ISaveService import ISaveService


@pytest.fixture(autouse=True)
def logged_player(monkeypatch: pytest.MonkeyPatch) -> None:
    """A player is logged in, as in the game, and the tests never call the API."""
    auth = FakeAuthService()
    auth.session.player = "testplayer"
    monkeypatch.setattr(IAuthService, "_instance", auth)


@pytest.fixture(autouse=True)
def save_service(monkeypatch: pytest.MonkeyPatch) -> FakeSaveService:
    """The saves are kept in memory instead of the API."""
    service = FakeSaveService()
    monkeypatch.setattr(ISaveService, "_instance", service)
    return service


@pytest.fixture(autouse=True)
def game_score_service(monkeypatch: pytest.MonkeyPatch) -> FakeGameScoreService:
    """Keep leaderboard API calls out of app unit and functional tests."""
    service = FakeGameScoreService()
    monkeypatch.setattr(IGameScoreService, "_instance", service)
    return service
