import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.shared.AuthManager import AuthManager
import ocd_api_rest.shared.CurrentPlayer as current_player_module
from ocd_api_rest.shared.CurrentPlayer import current_player_id


@pytest.fixture(autouse=True)
def manager(monkeypatch: pytest.MonkeyPatch) -> AuthManager:
    manager = AuthManager("test-secret")
    monkeypatch.setattr(AuthManager, "_instance", manager)
    return manager


def bearer(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_a_valid_token_gives_the_player_id(
    manager: AuthManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = MagicMock()
    repository.get = AsyncMock(return_value=Player(id=42, username="alice", pwd_hash="hash"))
    monkeypatch.setattr(current_player_module, "UserAuthRepository", lambda: repository)

    assert asyncio.run(current_player_id(bearer(manager.create_acces_token("42")))) == 42


def test_a_deleted_player_token_is_unauthorized(
    manager: AuthManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = MagicMock()
    repository.get = AsyncMock(return_value=None)
    monkeypatch.setattr(current_player_module, "UserAuthRepository", lambda: repository)

    with pytest.raises(HTTPException) as exception:
        asyncio.run(current_player_id(bearer(manager.create_acces_token("42"))))

    assert exception.value.status_code == 401


@pytest.mark.parametrize("token", ["not-a-token", AuthManager("other").create_acces_token("42")])
def test_an_invalid_token_returns_unauthorized(token: str) -> None:
    with pytest.raises(HTTPException) as exception:
        asyncio.run(current_player_id(bearer(token)))

    assert exception.value.status_code == 401


def test_a_missing_token_returns_unauthorized() -> None:
    with pytest.raises(HTTPException) as exception:
        asyncio.run(current_player_id(None))

    assert exception.value.status_code == 401


def test_a_token_whose_subject_is_not_an_id_returns_unauthorized(
    manager: AuthManager,
) -> None:
    with pytest.raises(HTTPException) as exception:
        asyncio.run(current_player_id(bearer(manager.create_acces_token("alice"))))

    assert exception.value.status_code == 401
