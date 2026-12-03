import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar
from unittest.mock import MagicMock

import pytest
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.repositorys.UserAuthRepository import UserAuthRepository
from ocd_api_rest.shared.FilterOption import FilterCondition, FilterOption

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def session() -> MagicMock:
    return MagicMock()


@pytest.fixture
def repository(session: MagicMock) -> UserAuthRepository:
    return UserAuthRepository(session=session)


@pytest.fixture
def player() -> Player:
    return Player(id=3, username="alice", pwd_hash="hash")


def test_model_property(repository: UserAuthRepository) -> None:
    assert repository.model is Player


def test_get_returns_matching_player(
    repository: UserAuthRepository, session: MagicMock, player: Player
) -> None:
    session.exec.return_value.first.return_value = player

    assert run(repository.get(3)) is player

    assert "player.id" in str(session.exec.call_args.args[0])


def test_get_by_username_returns_matching_player(
    repository: UserAuthRepository, session: MagicMock, player: Player
) -> None:
    session.exec.return_value.first.return_value = player

    assert run(repository.get_by_username("alice")) is player

    assert "player.username" in str(session.exec.call_args.args[0])


def test_create_adds_commits_and_refreshes(
    repository: UserAuthRepository, session: MagicMock, player: Player
) -> None:
    assert run(repository.create(player)) is player

    session.add.assert_called_once_with(player)
    session.commit.assert_called_once_with()
    session.refresh.assert_called_once_with(player)


def test_update_replaces_fields(
    repository: UserAuthRepository, session: MagicMock, player: Player
) -> None:
    session.exec.return_value.first.return_value = player

    result = run(repository.update(3, Player(username="bob", pwd_hash="new")))

    assert result is player
    assert player.username == "bob"
    assert player.pwd_hash == "new"
    assert player.is_admin is False
    session.commit.assert_called_once_with()


def test_update_missing_player_raises(
    repository: UserAuthRepository, session: MagicMock
) -> None:
    session.exec.return_value.first.return_value = None

    with pytest.raises(ValueError):
        run(repository.update(3, Player(username="bob", pwd_hash="new")))


def test_delete_existing_player(
    repository: UserAuthRepository, session: MagicMock, player: Player
) -> None:
    session.exec.return_value.first.return_value = player

    assert run(repository.delete(3)) is True

    session.delete.assert_called_once_with(player)


def test_delete_missing_player(
    repository: UserAuthRepository, session: MagicMock
) -> None:
    session.exec.return_value.first.return_value = None

    assert run(repository.delete(3)) is False


def test_filter_converts_id(repository: UserAuthRepository) -> None:
    assert repository._convert_filter_value("id", "4") == 4  # pyright: ignore[reportPrivateUsage]
    assert repository._convert_filter_value("username", "4") == "4"  # pyright: ignore[reportPrivateUsage]


@pytest.mark.parametrize(("value", "expected"), [("true", True), ("false", False)])
def test_filter_converts_admin_role(
    repository: UserAuthRepository, value: str, expected: bool
) -> None:
    assert repository._convert_filter_value("is_admin", value) is expected  # pyright: ignore[reportPrivateUsage]


def test_filter_rejects_invalid_admin_role(repository: UserAuthRepository) -> None:
    with pytest.raises(ValueError):
        repository._convert_filter_value("is_admin", "yes")  # pyright: ignore[reportPrivateUsage]


def test_get_all_can_filter_by_admin_role(
    repository: UserAuthRepository, session: MagicMock, player: Player
) -> None:
    session.exec.return_value.one.return_value = 1
    session.exec.return_value.all.return_value = [player]
    filters = FilterOption(
        filters=FilterCondition(field="is_admin", value="true"),
        count=2,
    )

    result = run(repository.getAll(filters))

    assert result.data == [player]
    assert "player.is_admin" in str(session.exec.call_args_list[0].args[0])


def test_filter_rejects_invalid_id(repository: UserAuthRepository) -> None:
    with pytest.raises(ValueError):
        repository._convert_filter_value("id", "abc")  # pyright: ignore[reportPrivateUsage]


def test_get_all_cannot_filter_on_password_hash(
    repository: UserAuthRepository,
) -> None:
    filters = FilterOption(filters=FilterCondition(field="pwd_hash", value="x"))

    with pytest.raises(ValueError):
        run(repository.getAll(filters))
