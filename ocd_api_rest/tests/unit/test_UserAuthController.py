import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from ocd_api_rest.controllers.UserAuthController import UserAuthController
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.dtos.TokenDTOOut import TokenDTOOut
from ocd_api_rest.dtos.UserAuthDTOIn import UserAuthDTOIn
from pydantic import ValidationError

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock_service = MagicMock()
    monkeypatch.setattr(UserAuthController, "_service", mock_service)
    return mock_service


@pytest.fixture
def credentials() -> UserAuthDTOIn:
    return UserAuthDTOIn(username="alice", password="pw")


def test_register_delegates_to_service(
    service: MagicMock, credentials: UserAuthDTOIn
) -> None:
    player = PlayerDTOOut(id=5, username="alice")
    service.register = AsyncMock(return_value=player)

    assert run(UserAuthController.register(credentials)) == player

    service.register.assert_awaited_once_with(credentials)


def test_register_taken_username_returns_409(
    service: MagicMock, credentials: UserAuthDTOIn
) -> None:
    service.register = AsyncMock(side_effect=ValueError("taken"))

    with pytest.raises(HTTPException) as error:
        run(UserAuthController.register(credentials))

    assert error.value.status_code == 409


def test_get_token_returns_bearer_token(
    service: MagicMock, credentials: UserAuthDTOIn
) -> None:
    service.getToken = AsyncMock(return_value="token")

    assert run(UserAuthController.getToken(credentials)) == TokenDTOOut(
        access_token="token", expires_in=24 * 3600, token_type="bearer"
    )

    service.getToken.assert_awaited_once_with("alice", "pw")


def test_get_token_wrong_credentials_returns_401(
    service: MagicMock, credentials: UserAuthDTOIn
) -> None:
    service.getToken = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as error:
        run(UserAuthController.getToken(credentials))

    assert error.value.status_code == 401


def test_refresh_gives_a_new_token_to_the_player_of_the_token(service: MagicMock) -> None:
    service.refresh_token = AsyncMock(return_value="new-token")

    assert run(UserAuthController.refresh(5)) == TokenDTOOut(access_token="new-token", expires_in=24 * 3600)

    service.refresh_token.assert_awaited_once_with(5)


def test_refresh_for_a_deleted_player_returns_401(service: MagicMock) -> None:
    service.refresh_token = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as error:
        run(UserAuthController.refresh(5))

    assert error.value.status_code == 401


def test_username_with_underscore_is_rejected() -> None:
    with pytest.raises(ValidationError):
        UserAuthDTOIn(username="jean_pierre", password="pw")
