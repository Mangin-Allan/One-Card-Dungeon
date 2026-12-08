"""Shared setup of the app tests."""

from collections.abc import Callable
from typing import ClassVar

import pytest
from fakes.FakeSaveService import FakeSaveService
from ocd_app.services.AutoSave import AutoSave
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.ISaveService import ISaveService
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor


class FakeInternationalisationService:
    """Return stable test labels without loading translation assets."""

    _values: ClassVar[dict[str, str]] = {
        "invite_invite_you": "INVITES YOU",
        "profile_leave_server_update": "MULTIPLAYER SERVER NEEDS UPDATE",
    }

    def getValue(self, key: str) -> str:
        return self._values.get(key, key)


@pytest.fixture
def i18n_service(monkeypatch: pytest.MonkeyPatch) -> FakeInternationalisationService:
    """Use in-memory labels so view tests do not depend on translation files."""
    service = FakeInternationalisationService()
    monkeypatch.setattr(
        InternationalisationService,
        "getInstance",
        classmethod(lambda _cls, _assets_directory=None: service),
    )
    return service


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


@pytest.fixture(autouse=True)
def main_thread_executor() -> None:
    """No call left by a previous test reaches this one."""
    MainThreadExecutor.clear()


@pytest.fixture(autouse=True)
def shared_lobby(monkeypatch: pytest.MonkeyPatch) -> FakePartyService:
    """The shared lobby is kept in memory: no test opens a connection to the game server."""
    service = FakePartyService()
    monkeypatch.setattr(IPartyService, "_instance", service)
    return service
