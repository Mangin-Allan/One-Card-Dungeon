# pyright: reportPrivateUsage=false

import asyncio
from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any, TypeVar, cast
from unittest.mock import AsyncMock, MagicMock

import pytest
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.dtos.TokenDTOOut import TokenDTOOut
from ocd_api_rest.dtos.UserAuthDTOIn import UserAuthDTOIn
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.entitys.RefreshTokenEntity import RefreshToken
from ocd_api_rest.repositorys.RefreshTokenRepository import RefreshTokenRepository
from ocd_api_rest.services.UserAuthService import UserAuthService
from ocd_api_rest.shared.AuthManager import AuthManager
from pwdlib import PasswordHash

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
    return UserAuthService(repository=repository, auth_manager=auth_manager, refresh_repository=MagicMock())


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


class FakeRefreshRepository:
    """The refresh tokens kept in memory, by hash."""

    def __init__(self) -> None:
        self.rows: dict[str, RefreshToken] = {}

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        return self.rows.get(token_hash)

    async def create(self, data: RefreshToken) -> RefreshToken:
        self.rows[data.token_hash] = data
        return data

    async def delete(self, data: RefreshToken) -> None:
        del self.rows[data.token_hash]


@pytest.fixture
def refresh_repository() -> FakeRefreshRepository:
    return FakeRefreshRepository()


@pytest.fixture
def token_service(repository: MagicMock, refresh_repository: FakeRefreshRepository) -> UserAuthService:
    """A service with a real token manager: real JWT and refresh tokens."""
    manager = AuthManager("test-secret")
    alice = Player(id=5, username="alice", pwd_hash=manager.hash_password("pw"))
    repository.get_by_username = AsyncMock(return_value=alice)
    return UserAuthService(
        repository=repository,
        auth_manager=manager,
        refresh_repository=cast(RefreshTokenRepository, refresh_repository),
    )


def login(service: UserAuthService) -> TokenDTOOut:
    tokens = run(service.getToken("alice", "pw"))
    assert tokens is not None
    return tokens


def test_a_login_gives_an_access_token_and_a_stored_refresh_token(
    token_service: UserAuthService, refresh_repository: FakeRefreshRepository
) -> None:
    tokens = login(token_service)

    assert AuthManager("test-secret").decode_token(tokens.access_token) == "5"
    assert tokens.expires_in == 15 * 60
    (stored,) = refresh_repository.rows.values()
    assert stored.id_player == 5
    assert stored.token_hash == AuthManager.hash_refresh_token(tokens.refresh_token)
    assert stored.token_hash != tokens.refresh_token


def test_wrong_credentials_give_no_token(
    token_service: UserAuthService, repository: MagicMock, refresh_repository: FakeRefreshRepository
) -> None:
    assert run(token_service.getToken("alice", "bad")) is None
    repository.get_by_username = AsyncMock(return_value=None)
    assert run(token_service.getToken("nobody", "pw")) is None
    assert refresh_repository.rows == {}


def test_a_refresh_token_gives_new_tokens_once(
    token_service: UserAuthService, refresh_repository: FakeRefreshRepository
) -> None:
    first = login(token_service)

    renewed = run(token_service.refresh(first.refresh_token))

    assert renewed is not None
    assert renewed.refresh_token != first.refresh_token
    assert AuthManager("test-secret").decode_token(renewed.access_token) == "5"
    assert run(token_service.refresh(first.refresh_token)) is None
    assert len(refresh_repository.rows) == 1


def test_an_expired_refresh_token_is_refused_and_forgotten(
    token_service: UserAuthService, refresh_repository: FakeRefreshRepository
) -> None:
    tokens = login(token_service)
    (stored,) = refresh_repository.rows.values()
    stored.expires_at = datetime.now(UTC) - timedelta(seconds=1)

    assert run(token_service.refresh(tokens.refresh_token)) is None
    assert refresh_repository.rows == {}


def test_an_unknown_refresh_token_is_refused(token_service: UserAuthService) -> None:
    assert run(token_service.refresh("made-up")) is None


def test_a_logout_ends_the_session(
    token_service: UserAuthService, refresh_repository: FakeRefreshRepository
) -> None:
    tokens = login(token_service)

    run(token_service.logout(tokens.refresh_token))
    run(token_service.logout(tokens.refresh_token))

    assert refresh_repository.rows == {}
    assert run(token_service.refresh(tokens.refresh_token)) is None


def test_a_hash_made_with_the_old_settings_is_made_again_at_login(repository: MagicMock) -> None:
    manager = AuthManager("test-secret")
    old_hash = PasswordHash.recommended().hash("pw")  # 64 MiB, 3 passes, 4 threads
    alice = Player(id=5, username="alice", pwd_hash=old_hash)
    repository.get_by_username = AsyncMock(return_value=alice)
    repository.update = AsyncMock(return_value=alice)
    service = UserAuthService(
        repository=repository,
        auth_manager=manager,
        refresh_repository=cast(RefreshTokenRepository, FakeRefreshRepository()),
    )

    assert run(service.getToken("alice", "pw")) is not None

    repository.update.assert_awaited_once_with(5, alice)
    assert alice.pwd_hash != old_hash
    assert "m=19456,t=2,p=1" in alice.pwd_hash
    assert manager.verify_password("pw", alice.pwd_hash)


def test_a_hash_with_the_current_settings_is_kept_at_login(
    token_service: UserAuthService, repository: MagicMock
) -> None:
    repository.update = AsyncMock()

    login(token_service)

    repository.update.assert_not_awaited()
