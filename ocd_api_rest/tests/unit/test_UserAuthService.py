# pyright: reportPrivateUsage=false

import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar
from unittest.mock import AsyncMock, MagicMock

import pytest
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.dtos.UserAuthDTOIn import UserAuthDTOIn
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.services.UserAuthService import UserAuthService

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def repository() -> MagicMock:
    return MagicMock()


@pytest.fixture
def auth_manager() -> MagicMock:
    manager = MagicMock()
    manager.hash_password.return_value = "hashed"
    manager.create_acces_token.return_value = "token"
    return manager


@pytest.fixture
def service(repository: MagicMock, auth_manager: MagicMock) -> UserAuthService:
    return UserAuthService(repository=repository, auth_manager=auth_manager)


def test_register_hashes_password_and_returns_player(
    service: UserAuthService, repository: MagicMock
) -> None:
    repository.get_by_username = AsyncMock(return_value=None)
    repository.create = AsyncMock(
        return_value=Player(id=5, username="alice", pwd_hash="hashed")
    )

    result = run(service.register(UserAuthDTOIn(username="alice", password="pw")))

    assert result == PlayerDTOOut(id=5, username="alice")
    created: Player = repository.create.await_args.args[0]
    assert created.username == "alice"
    assert created.pwd_hash == "hashed"


def test_register_rejects_taken_username(
    service: UserAuthService, repository: MagicMock
) -> None:
    repository.get_by_username = AsyncMock(
        return_value=Player(id=5, username="alice", pwd_hash="hashed")
    )
    repository.create = AsyncMock()

    with pytest.raises(ValueError):
        run(service.register(UserAuthDTOIn(username="alice", password="pw")))

    repository.create.assert_not_awaited()


def test_register_raises_when_id_missing(
    service: UserAuthService, repository: MagicMock
) -> None:
    repository.get_by_username = AsyncMock(return_value=None)
    repository.create = AsyncMock(
        return_value=Player(id=None, username="alice", pwd_hash="hashed")
    )

    with pytest.raises(RuntimeError):
        run(service.register(UserAuthDTOIn(username="alice", password="pw")))


def test_get_token_with_right_credentials(
    service: UserAuthService, repository: MagicMock, auth_manager: MagicMock
) -> None:
    repository.get_by_username = AsyncMock(
        return_value=Player(id=5, username="alice", pwd_hash="hashed")
    )
    auth_manager.verify_password.return_value = True

    assert run(service.getToken("alice", "pw")) == "token"

    auth_manager.verify_password.assert_called_once_with("pw", "hashed")
    auth_manager.create_acces_token.assert_called_once_with("5")


def test_get_token_with_wrong_password(
    service: UserAuthService, repository: MagicMock, auth_manager: MagicMock
) -> None:
    repository.get_by_username = AsyncMock(
        return_value=Player(id=5, username="alice", pwd_hash="hashed")
    )
    auth_manager.verify_password.return_value = False

    assert run(service.getToken("alice", "bad")) is None

    auth_manager.create_acces_token.assert_not_called()


def test_get_token_with_unknown_user(
    service: UserAuthService, repository: MagicMock
) -> None:
    repository.get_by_username = AsyncMock(return_value=None)

    assert run(service.getToken("nobody", "pw")) is None


def test_refresh_token_gives_a_new_token_to_an_existing_player(
    service: UserAuthService, repository: MagicMock, auth_manager: MagicMock
) -> None:
    repository.get = AsyncMock(return_value=Player(id=5, username="alice", pwd_hash="hashed"))

    assert run(service.refresh_token(5)) == "token"

    auth_manager.create_acces_token.assert_called_once_with("5")


def test_refresh_token_refuses_a_deleted_player(
    service: UserAuthService, repository: MagicMock, auth_manager: MagicMock
) -> None:
    repository.get = AsyncMock(return_value=None)

    assert run(service.refresh_token(5)) is None
    auth_manager.create_acces_token.assert_not_called()
