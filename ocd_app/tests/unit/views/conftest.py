"""Shared setup of the view tests: the pictures of the game, and a lobby without server."""

from pathlib import Path

import pytest
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.shared.IPartyService import IPartyService

ASSETS_DIRECTORY = Path(__file__).resolve().parents[3] / "assets"


@pytest.fixture(autouse=True)
def lobby(monkeypatch: pytest.MonkeyPatch) -> FakePartyService:
    """The lobby of the main menu, kept in memory: no connection to the game server."""
    service = FakePartyService()
    monkeypatch.setattr(IPartyService, "_instance", service)
    return service


@pytest.fixture(autouse=True)
def assets() -> None:
    """The pictures of the game (the main menu draws swords and the log out icon)."""
    AssetManager.instance(str(ASSETS_DIRECTORY))
