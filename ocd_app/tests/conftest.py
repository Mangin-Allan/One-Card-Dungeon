"""Shared setup of the app tests."""

from collections.abc import Callable

import pytest
from fakes.FakeSaveService import FakeSaveService
from ocd_app.services.AutoSave import AutoSave
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.ISaveService import ISaveService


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
def autosave_now(monkeypatch: pytest.MonkeyPatch) -> None:
    """The autosave writes the crash copy at once instead of in a thread, so the tests can check it."""

    def run_now(job: Callable[[], None]) -> None:
        job()

    monkeypatch.setattr(AutoSave, "start_thread", staticmethod(run_now))
