import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from ocd_api_rest.controllers.UserAuthController import UserAuthController
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.dtos.RefreshDTOIn import RefreshDTOIn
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


TOKENS = TokenDTOOut(access_token="access", refresh_token="refresh", expires_in=900)


def test_get_token_returns_the_tokens(service: MagicMock, credentials: UserAuthDTOIn) -> None:
    service.getToken = AsyncMock(return_value=TOKENS)

    assert run(UserAuthController.getToken(credentials)) == TOKENS

    service.getToken.assert_awaited_once_with("alice", "pw")


def test_get_token_wrong_credentials_returns_401(
    service: MagicMock, credentials: UserAuthDTOIn
) -> None:
    service.getToken = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as error:
        run(UserAuthController.getToken(credentials))

    assert error.value.status_code == 401


def test_refresh_gives_new_tokens(service: MagicMock) -> None:
    service.refresh = AsyncMock(return_value=TOKENS)

    assert run(UserAuthController.refresh(RefreshDTOIn(refresh_token="refresh"))) == TOKENS

    service.refresh.assert_awaited_once_with("refresh")


def test_a_refused_refresh_returns_401(service: MagicMock) -> None:
    service.refresh = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as error:
        run(UserAuthController.refresh(RefreshDTOIn(refresh_token="used")))

    assert error.value.status_code == 401


def test_logout_ends_the_session(service: MagicMock) -> None:
    service.logout = AsyncMock(return_value=None)

    run(UserAuthController.logout(RefreshDTOIn(refresh_token="refresh")))

    service.logout.assert_awaited_once_with("refresh")


def test_username_with_underscore_is_rejected() -> None:
    with pytest.raises(ValidationError):
        UserAuthDTOIn(username="jean_pierre", password="pw")
