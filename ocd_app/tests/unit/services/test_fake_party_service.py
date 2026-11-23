import pytest
from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.services.IPartyService import IPartyService
from ocd_app.services.WebSocketBridge import WebSocketBridge


def test_search_finds_the_players_whose_pseudo_contains_the_text() -> None:
    assert FakePartyService(["alice", "bob", "alicia"]).search("ali", exclude=None) == ["alice", "alicia"]


def test_search_ignores_the_case() -> None:
    assert FakePartyService(["Alice"]).search("aLI", exclude=None) == ["Alice"]


def test_search_never_finds_the_player_himself() -> None:
    assert FakePartyService(["alice", "bob"]).search("", exclude="alice") == ["bob"]


def test_the_service_is_shared(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(IPartyService, "_instance", None)
    monkeypatch.setattr(WebSocketBridge, "start", lambda self: None)

    assert IPartyService.instance() is IPartyService.instance()
