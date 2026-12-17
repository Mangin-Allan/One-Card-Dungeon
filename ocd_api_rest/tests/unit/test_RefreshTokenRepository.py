import asyncio
from collections.abc import Coroutine
from datetime import UTC, datetime
from typing import Any, TypeVar
from unittest.mock import MagicMock

import pytest
from ocd_api_rest.entitys.RefreshTokenEntity import RefreshToken
from ocd_api_rest.repositorys.RefreshTokenRepository import RefreshTokenRepository
from sqlalchemy.exc import SQLAlchemyError

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def session() -> MagicMock:
    return MagicMock()


@pytest.fixture
def repository(session: MagicMock) -> RefreshTokenRepository:
    return RefreshTokenRepository(session=session)


@pytest.fixture
def token() -> RefreshToken:
    return RefreshToken(id=1, id_player=5, token_hash="abc", expires_at=datetime(2026, 11, 25, tzinfo=UTC))


def test_get_by_hash_searches_the_hash(
    repository: RefreshTokenRepository, session: MagicMock, token: RefreshToken
) -> None:
    session.exec.return_value.first.return_value = token

    assert run(repository.get_by_hash("abc")) is token

    assert "refreshtoken.token_hash" in str(session.exec.call_args.args[0])


def test_create_adds_commits_and_refreshes(
    repository: RefreshTokenRepository, session: MagicMock, token: RefreshToken
) -> None:
    assert run(repository.create(token)) is token

    session.add.assert_called_once_with(token)
    session.commit.assert_called_once_with()
    session.refresh.assert_called_once_with(token)


def test_delete_removes_and_commits(
    repository: RefreshTokenRepository, session: MagicMock, token: RefreshToken
) -> None:
    run(repository.delete(token))

    session.delete.assert_called_once_with(token)
    session.commit.assert_called_once_with()


def test_delete_for_player_revokes_all_refresh_tokens(
    repository: RefreshTokenRepository, session: MagicMock
) -> None:
    run(repository.delete_for_player(5))

    assert "refreshtoken.id_player" in str(session.exec.call_args.args[0])
    session.commit.assert_called_once_with()


def test_a_sql_error_rolls_back(
    repository: RefreshTokenRepository, session: MagicMock, token: RefreshToken
) -> None:
    session.commit.side_effect = SQLAlchemyError("boom")

    with pytest.raises(SQLAlchemyError):
        run(repository.create(token))

    session.rollback.assert_called_once_with()
