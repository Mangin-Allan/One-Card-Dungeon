"""Shared setup of the app tests."""

import pytest
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.IAuthService import IAuthService


@pytest.fixture(autouse=True)
def logged_player(monkeypatch: pytest.MonkeyPatch) -> None:
    """A player is logged in, as in the game, and the tests never call the API."""
    auth = FakeAuthService()
    auth.session.player = "testplayer"
    monkeypatch.setattr(IAuthService, "_instance", auth)
