import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from ocd_api_rest.controllers.PlayerController import PlayerController
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.services.UserAuthService import UserAuthService

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock_service = MagicMock()
    monkeypatch.setattr(PlayerController, "_service", mock_service)
    return mock_service


def test_a_known_username_gives_the_player(service: MagicMock) -> None:
    player = PlayerDTOOut(id=2, username="bob")
    service.get_by_username = AsyncMock(return_value=player)

    assert run(PlayerController.get_by_username("bob", 1)) == player

    service.get_by_username.assert_awaited_once_with("bob")


def test_an_unknown_username_returns_not_found(service: MagicMock) -> None:
    service.get_by_username = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as exception:
        run(PlayerController.get_by_username("ghost", 1))

    assert exception.value.status_code == 404


def test_service_get_by_username_hides_the_password_hash() -> None:
    repository = MagicMock()
    repository.get_by_username = AsyncMock(
        return_value=Player(id=2, username="bob", pwd_hash="hash")
    )
    service = UserAuthService(repository=repository, auth_manager=MagicMock(), refresh_repository=MagicMock())

    assert run(service.get_by_username("bob")) == PlayerDTOOut(id=2, username="bob")


def test_service_get_by_username_unknown() -> None:
    repository = MagicMock()
    repository.get_by_username = AsyncMock(return_value=None)
    service = UserAuthService(repository=repository, auth_manager=MagicMock(), refresh_repository=MagicMock())

    assert run(service.get_by_username("ghost")) is None
