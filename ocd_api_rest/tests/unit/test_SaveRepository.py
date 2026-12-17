# pyright: reportPrivateUsage=false

import asyncio
from collections.abc import Coroutine
from datetime import UTC, datetime
from typing import Any, TypeVar
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from ocd_api_rest.entitys.SaveEntity import Save
from ocd_api_rest.repositorys.SaveRepository import SaveRepository
from sqlalchemy.exc import SQLAlchemyError

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def session() -> MagicMock:
    return MagicMock()


@pytest.fixture
def repository(session: MagicMock) -> SaveRepository:
    return SaveRepository(session=session)


def test_model_property(repository: SaveRepository) -> None:
    assert repository.model is Save


def test_init_uses_explicit_session(session: MagicMock) -> None:
    repository = SaveRepository(session=session)

    assert repository.session is session


def test_init_uses_sql_engine_session_when_session_is_omitted(session: MagicMock) -> None:
    with patch(
        "ocd_api_rest.repositorys.SqlRepository.SqlEngine.getSession",
        return_value=session,
    ) as get_session:
        repository = SaveRepository()

    get_session.assert_called_once_with()
    assert repository.session is session


def test_get_returns_matching_save(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    save = Save(id=7, name="Boss", path="/boss.json")
    session.exec.return_value.first.return_value = save

    assert run(repository.get(7)) is save

    statement = session.exec.call_args.args[0]
    assert "save.id" in str(statement)


def test_get_returns_none_when_save_does_not_exist(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    session.exec.return_value.first.return_value = None

    assert run(repository.get(404)) is None


def test_get_propagates_session_error(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    session.exec.side_effect = RuntimeError("database unavailable")

    with pytest.raises(RuntimeError, match="database unavailable"):
        run(repository.get(7))


def test_create_adds_commits_refreshes_and_returns_save(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    save = Save(name="First", path="/first.json")

    result = run(repository.create(save))

    assert result is save
    session.add.assert_called_once_with(save)
    session.commit.assert_called_once_with()
    session.refresh.assert_called_once_with(save)


def test_create_propagates_commit_error_without_refresh(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    save = Save(name="First", path="/first.json")
    session.commit.side_effect = RuntimeError("database unavailable")

    with pytest.raises(RuntimeError, match="database unavailable"):
        run(repository.create(save))

    session.add.assert_called_once_with(save)
    session.commit.assert_called_once_with()
    session.refresh.assert_not_called()


def test_create_propagates_refresh_error_after_commit(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    save = Save(name="First", path="/first.json")
    session.refresh.side_effect = RuntimeError("refresh failed")

    with pytest.raises(RuntimeError, match="refresh failed"):
        run(repository.create(save))

    session.commit.assert_called_once_with()
    session.refresh.assert_called_once_with(save)


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        ("id", "12", 12),
        ("id_player_1", "-3", -3),
        ("id_player_2", "0", 0),
        ("name", "Alpha", "Alpha"),
        ("path", "/tmp/save.json", "/tmp/save.json"),
        ("id_base_save", "7", 7),
        ("is_crash", "true", True),
        ("is_crash", "false", False),
    ],
)
def test_convert_filter_value(
    repository: SaveRepository,
    key: str,
    value: str,
    expected: str | int,
) -> None:
    assert repository._convert_filter_value(key, value) == expected


@pytest.mark.parametrize("key", ["id", "id_player_1", "id_player_2"])
def test_convert_filter_value_rejects_non_integer_fields(
    repository: SaveRepository,
    key: str,
) -> None:
    with pytest.raises(
        ValueError,
        match=f"Invalid integer value for Save field '{key}'",
    ):
        repository._convert_filter_value(key, "not-an-integer")


def test_convert_filter_value_rejects_non_boolean_is_crash(repository: SaveRepository) -> None:
    with pytest.raises(ValueError, match="Invalid boolean value for Save field 'is_crash'"):
        repository._convert_filter_value("is_crash", "yes")


def test_get_crash_of_returns_the_crash_save_of_a_save(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    crash = Save(id=8, name="Boss", path="saves/crash_alice_8.json", is_crash=True, id_base_save=7)
    session.exec.return_value.first.return_value = crash

    assert run(repository.get_crash_of(7)) is crash

    statement = str(session.exec.call_args.args[0])
    assert "save.is_crash IS true" in statement
    assert "save.id_base_save =" in statement


def test_get_crashes_before_returns_old_crash_saves(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    crash = Save(id=8, name="Boss", path="saves/crash_alice_8.json", is_crash=True)
    session.exec.return_value.all.return_value = [crash]

    assert run(repository.get_crashes_before(datetime(2026, 1, 1, tzinfo=UTC))) == [crash]

    statement = str(session.exec.call_args.args[0])
    assert "save.is_crash IS true" in statement
    assert "save.saved_at <" in statement


def test_get_crashes_before_rolls_back_on_sql_error(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    session.exec.side_effect = SQLAlchemyError("database unavailable")

    with pytest.raises(SQLAlchemyError):
        run(repository.get_crashes_before(datetime(2026, 1, 1, tzinfo=UTC)))

    session.rollback.assert_called_once_with()


def test_update_updates_found_save_and_persists_it(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    existing = Save(id=5, name="Old", path="/old", id_player_1=1, id_player_2=2)
    incoming = Save(name="New", path="/new", id_player_1=3, id_player_2=None, is_crash=True, id_base_save=4)
    repository.get = AsyncMock(return_value=existing)

    result = run(repository.update(5, incoming))

    assert result is existing
    assert existing.name == "New"
    assert existing.path == "/new"
    assert existing.id_player_1 == 3
    assert existing.id_player_2 is None
    assert existing.is_crash
    assert existing.id_base_save == 4
    repository.get.assert_called_once_with(5)
    session.commit.assert_called_once_with()
    session.refresh.assert_called_once_with(existing)


def test_update_rejects_unknown_save(repository: SaveRepository) -> None:
    repository.get = AsyncMock(return_value=None)
    incoming = Save(name="New", path="/new")

    with pytest.raises(ValueError, match="Save with id 404 not found"):
        run(repository.update(404, incoming))

    repository.get.assert_called_once_with(404)


def test_update_propagates_commit_error(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    existing = Save(id=5, name="Old", path="/old")
    incoming = Save(name="New", path="/new")
    repository.get = AsyncMock(return_value=existing)
    session.commit.side_effect = RuntimeError("database unavailable")

    with pytest.raises(RuntimeError, match="database unavailable"):
        run(repository.update(5, incoming))

    assert existing.name == "New"
    session.commit.assert_called_once_with()
    session.refresh.assert_not_called()


def test_update_propagates_refresh_error_after_commit(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    existing = Save(id=5, name="Old", path="/old")
    incoming = Save(name="New", path="/new")
    repository.get = AsyncMock(return_value=existing)
    session.refresh.side_effect = RuntimeError("refresh failed")

    with pytest.raises(RuntimeError, match="refresh failed"):
        run(repository.update(5, incoming))

    session.commit.assert_called_once_with()
    session.refresh.assert_called_once_with(existing)


def test_delete_removes_found_save_and_returns_true(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    existing = Save(id=5, name="Old", path="/old")
    repository.get = AsyncMock(return_value=existing)

    assert run(repository.delete(5)) is True

    repository.get.assert_called_once_with(5)
    session.delete.assert_called_once_with(existing)
    session.commit.assert_called_once_with()


def test_delete_returns_false_when_save_does_not_exist(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    repository.get = AsyncMock(return_value=None)

    assert run(repository.delete(404)) is False

    repository.get.assert_called_once_with(404)
    session.delete.assert_not_called()
    session.commit.assert_not_called()


def test_delete_propagates_commit_error(
    repository: SaveRepository,
    session: MagicMock,
) -> None:
    existing = Save(id=5, name="Old", path="/old")
    repository.get = AsyncMock(return_value=existing)
    session.commit.side_effect = RuntimeError("database unavailable")

    with pytest.raises(RuntimeError, match="database unavailable"):
        run(repository.delete(5))

    session.delete.assert_called_once_with(existing)
    session.commit.assert_called_once_with()
