# pyright: reportPrivateUsage=false

import asyncio
from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any, TypeVar, cast
from unittest.mock import AsyncMock, MagicMock

import pytest
from ocd_api_rest.dtos.SaveDTOIn import SaveDTOIn
from ocd_api_rest.entitys.FileEntity import FileEntity
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.entitys.SaveEntity import Save
from ocd_api_rest.services.SaveService import SaveService
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def service() -> SaveService:
    return SaveService(
        save_repository=MagicMock(),
        file_repository=MagicMock(),
        user_repository=MagicMock(),
    )


@pytest.fixture
def save_repository(service: SaveService) -> MagicMock:
    return service._saveRepository # type: ignore <- c'est un mock pour les tests donc ok


@pytest.fixture
def file_repository(service: SaveService) -> MagicMock:
    return service._fileRepositry # type: ignore <- c'est un mock pour les tests donc ok


@pytest.fixture
def user_repository(service: SaveService) -> MagicMock:
    players = {
        1: Player(id=1, username="alice", pwd_hash="x"),
        2: Player(id=2, username="bob", pwd_hash="x"),
        3: Player(id=3, username="carol", pwd_hash="x"),
    }
    repository = cast(MagicMock, service._userRepository)
    repository.get = AsyncMock(side_effect=players.get)
    return repository


@pytest.fixture
def save_input() -> SaveDTOIn:
    return SaveDTOIn(name="Boss", id_player_1=1, id_player_2=2, data='{"level": 3}')


def test_get_returns_none_when_save_does_not_exist(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(return_value=None)

    assert run(service.get(7)) is None

    save_repository.get.assert_awaited_once_with(7)
    file_repository.get.assert_not_called()


def test_get_returns_save_with_file_data(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    save = Save(id=7, name="Boss", path="7-Boss", id_player_1=1, id_player_2=2)
    save_repository.get = AsyncMock(return_value=save)
    file_repository.get = AsyncMock(
        return_value=FileEntity(path="7-Boss", data='{"level": 3}')
    )

    result = run(service.get(7))

    assert result is not None
    assert result.model_dump(exclude={"saved_at"}) == {
        "id": 7,
        "name": "Boss",
        "id_player_1": 1,
        "id_player_2": 2,
        "players": ["alice", "bob"],
        "data": '{"level": 3}',
        "is_crash": False,
        "id_base_save": None,
    }
    file_repository.get.assert_awaited_once_with("7-Boss")


def test_get_rejects_save_without_path(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(
        return_value=Save(id=7, name="Boss", path=None)
    )

    with pytest.raises(RuntimeError):
        run(service.get(7))

    file_repository.get.assert_not_called()


def test_get_rejects_missing_file(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(
        return_value=Save(id=7, name="Boss", path="7-Boss")
    )
    file_repository.get = AsyncMock(return_value=None)

    with pytest.raises(FileNotFoundError):
        run(service.get(7))


def test_get_all_maps_saves_without_loading_files(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    filters = FilterOption(page=1, count=10)
    save_repository.getAll = AsyncMock(
        return_value=ResponcePage(
            page=1,
            total_page=1,
            data=[
                Save(id=7, name="Boss", path="7-Boss", id_player_1=1, id_player_2=2),
                Save(id=8, name="Minion", path="8-Minion"),
            ],
        )
    )

    result = run(service.getAll(filters))

    assert result.model_dump(exclude={"data": {"__all__": {"saved_at"}}}) == {
        "page": 1,
        "total_page": 1,
        "data": [
            {
                "id": 7,
                "name": "Boss",
                "id_player_1": 1,
                "id_player_2": 2,
                "players": ["alice", "bob"],
                "data": None,
                "is_crash": False,
                "id_base_save": None,
            },
            {
                "id": 8,
                "name": "Minion",
                "id_player_1": None,
                "id_player_2": None,
                "players": [],
                "data": None,
                "is_crash": False,
                "id_base_save": None,
            },
        ],
    }
    save_repository.getAll.assert_awaited_once_with(filters)
    file_repository.get.assert_not_called()


def test_get_all_looks_up_each_player_once(
    service: SaveService,
    save_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    save_repository.getAll = AsyncMock(
        return_value=ResponcePage(
            page=1,
            total_page=1,
            data=[
                Save(id=7, name="a", path="p7", id_player_1=1, id_player_2=2),
                Save(id=8, name="b", path="p8", id_player_1=1, id_player_2=2),
                Save(id=9, name="c", path="p9", id_player_1=1),
            ],
        )
    )

    result = run(service.getAll(FilterOption(page=1, count=10)))

    assert [save.players for save in result.data] == [["alice", "bob"], ["alice", "bob"], ["alice"]]
    assert user_repository.get.await_count == 2


def test_get_all_rejects_save_without_id(
    service: SaveService,
    save_repository: MagicMock,
) -> None:
    save_repository.getAll = AsyncMock(
        return_value=ResponcePage(
            page=1,
            total_page=1,
            data=[Save(name="Broken", path="broken")],
        )
    )

    with pytest.raises(RuntimeError):
        run(service.getAll(FilterOption(page=1, count=10)))


def test_create_persists_save_then_file_then_save_path(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
    save_input: SaveDTOIn,
) -> None:
    created_save = Save(
        id=7,
        name=save_input.name,
        id_player_1=save_input.id_player_1,
        id_player_2=save_input.id_player_2,
        path=None,
    )
    updated_save = created_save.model_copy(update={"path": "saves/alice_bob_7.json"})
    save_repository.create = AsyncMock(return_value=created_save)
    file_repository.create = AsyncMock(
        return_value=FileEntity(path="saves/alice_bob_7.json", data=save_input.data)
    )
    save_repository.update = AsyncMock(return_value=updated_save)

    result = run(service.create(save_input))

    assert result.model_dump(exclude={"saved_at"}) == {
        "id": 7,
        "name": "Boss",
        "id_player_1": 1,
        "id_player_2": 2,
        "players": ["alice", "bob"],
        "data": None,
        "is_crash": False,
        "id_base_save": None,
    }
    save_repository.create.assert_awaited_once()
    file_repository.create.assert_awaited_once_with(
        FileEntity(path="saves/alice_bob_7.json", data='{"level": 3}')
    )
    save_repository.update.assert_awaited_once_with(7, created_save)
    assert created_save.path == "saves/alice_bob_7.json"


def test_create_solo_save_path_has_one_name(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    created_save = Save(id=7, name="Solo", id_player_1=1, path=None)
    save_repository.create = AsyncMock(return_value=created_save)
    file_repository.create = AsyncMock(
        return_value=FileEntity(path="saves/alice_7.json", data="x")
    )
    save_repository.update = AsyncMock(return_value=created_save)

    run(service.create(SaveDTOIn(name="Solo", id_player_1=1, data="x")))

    file_repository.create.assert_awaited_once_with(
        FileEntity(path="saves/alice_7.json", data="x")
    )


def test_create_crash_save_path_starts_with_crash(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    created_save = Save(id=8, name="Boss", id_player_1=1, id_player_2=2, path=None)
    save_repository.create = AsyncMock(return_value=created_save)
    file_repository.create = AsyncMock(
        return_value=FileEntity(path="saves/crash_alice_bob_8.json", data="x")
    )
    save_repository.update = AsyncMock(return_value=created_save)

    run(service.create(SaveDTOIn(name="Boss", id_player_1=1, id_player_2=2, data="x", is_crash=True)))

    file_repository.create.assert_awaited_once_with(
        FileEntity(path="saves/crash_alice_bob_8.json", data="x")
    )
    inserted: Save = save_repository.create.await_args.args[0]
    assert inserted.is_crash


def test_create_crash_save_of_a_save_keeps_its_base(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    created_save = Save(id=8, name="Solo", id_player_1=1, path=None)
    save_repository.get_crash_of = AsyncMock(return_value=None)
    save_repository.create = AsyncMock(return_value=created_save)
    file_repository.create = AsyncMock(
        return_value=FileEntity(path="saves/crash_alice_8.json", data="x")
    )
    save_repository.update = AsyncMock(return_value=created_save)

    run(service.create(SaveDTOIn(name="Solo", id_player_1=1, data="x", is_crash=True, id_base_save=7)))

    save_repository.get_crash_of.assert_awaited_once_with(7)
    inserted: Save = save_repository.create.await_args.args[0]
    assert inserted.id_base_save == 7
    file_repository.create.assert_awaited_once_with(
        FileEntity(path="saves/crash_alice_8.json", data="x")
    )


def test_create_crash_save_replaces_the_crash_save_of_the_same_save(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    crash = Save(
        id=8, name="Solo", path="saves/crash_alice_8.json", id_player_1=1, is_crash=True, id_base_save=7
    )
    save_repository.get_crash_of = AsyncMock(return_value=crash)
    save_repository.get = AsyncMock(return_value=crash)
    save_repository.update = AsyncMock(return_value=crash)
    save_repository.create = AsyncMock()
    file_repository.update = AsyncMock()

    result = run(service.create(
        SaveDTOIn(name="Solo", id_player_1=1, data="later", is_crash=True, id_base_save=7)
    ))

    assert result.id == 8
    save_repository.create.assert_not_called()
    file_repository.update.assert_awaited_once_with(
        "saves/crash_alice_8.json", FileEntity(path="saves/crash_alice_8.json", data="later")
    )


def test_create_rejects_unknown_player_before_insert(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    save_repository.create = AsyncMock()

    with pytest.raises(ValueError):
        run(service.create(SaveDTOIn(name="Boss", id_player_1=1, id_player_2=99, data="x")))

    save_repository.create.assert_not_awaited()
    file_repository.create.assert_not_called()


def test_create_rejects_save_without_id(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
    save_input: SaveDTOIn,
) -> None:
    save_repository.create = AsyncMock(
        return_value=Save(name=save_input.name, path=None)
    )

    with pytest.raises(RuntimeError):
        run(service.create(save_input))

    file_repository.create.assert_not_called()


def test_update_rejects_unknown_save(
    service: SaveService,
    save_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(return_value=None)

    with pytest.raises(ValueError):
        run(service.update(7, SaveDTOIn(name="New", id_player_1=1, id_player_2=2, data="x")))


def test_update_rejects_save_without_path(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(return_value=Save(id=7, name="Boss", path=None))

    with pytest.raises(RuntimeError):
        run(service.update(7, SaveDTOIn(name="New", id_player_1=1, id_player_2=2, data="x")))

    file_repository.update.assert_not_called()


def test_update_same_players_rewrites_same_file(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    save = Save(id=7, name="Boss", path="saves/alice_bob_7.json", id_player_1=1, id_player_2=2)
    save_repository.get = AsyncMock(return_value=save)
    save_repository.update = AsyncMock(return_value=save)
    file_repository.update = AsyncMock()
    file_repository.create = AsyncMock()
    data = SaveDTOIn(name="New Boss", id_player_1=1, id_player_2=2, data="new data")

    result = run(service.update(7, data))

    assert result.name == "New Boss"
    file_repository.update.assert_awaited_once_with(
        "saves/alice_bob_7.json",
        FileEntity(path="saves/alice_bob_7.json", data="new data"),
    )
    file_repository.create.assert_not_called()
    save_repository.update.assert_awaited_once_with(7, save)


def test_update_new_players_moves_file(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    save = Save(id=7, name="Boss", path="saves/alice_bob_7.json", id_player_1=1, id_player_2=2)
    save_repository.get = AsyncMock(return_value=save)
    save_repository.update = AsyncMock(return_value=save)
    file_repository.update = AsyncMock()
    file_repository.create = AsyncMock(
        return_value=FileEntity(path="saves/carol_7.json", data="new data")
    )
    file_repository.delete = AsyncMock(return_value=True)
    data = SaveDTOIn(name="Boss", id_player_1=3, id_player_2=None, data="new data")

    result = run(service.update(7, data))

    assert result.id_player_1 == 3
    assert result.id_player_2 is None
    file_repository.create.assert_awaited_once_with(
        FileEntity(path="saves/carol_7.json", data="new data")
    )
    file_repository.delete.assert_awaited_once_with("saves/alice_bob_7.json")
    file_repository.update.assert_not_called()
    assert save.path == "saves/carol_7.json"


def test_update_crash_save_to_normal_save_renames_its_file(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    save = Save(id=8, name="Solo", path="saves/crash_alice_8.json", id_player_1=1, is_crash=True)
    save_repository.get = AsyncMock(return_value=save)
    save_repository.update = AsyncMock(return_value=save)
    file_repository.create = AsyncMock(return_value=FileEntity(path="saves/alice_8.json", data="x"))
    file_repository.delete = AsyncMock(return_value=True)

    result = run(service.update(8, SaveDTOIn(name="Solo", id_player_1=1, data="x")))

    assert not result.is_crash
    file_repository.create.assert_awaited_once_with(FileEntity(path="saves/alice_8.json", data="x"))
    file_repository.delete.assert_awaited_once_with("saves/crash_alice_8.json")


def test_update_rejects_unknown_player(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
    user_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(
        return_value=Save(id=7, name="Boss", path="saves/alice_7.json", id_player_1=1)
    )

    with pytest.raises(ValueError):
        run(service.update(7, SaveDTOIn(name="Boss", id_player_1=99, data="x")))

    file_repository.update.assert_not_called()


def test_delete_rejects_unknown_save(
    service: SaveService,
    save_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(return_value=None)

    with pytest.raises(ValueError):
        run(service.delete(7))


def test_delete_rejects_save_without_path(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(return_value=Save(id=7, name="Boss", path=None))

    with pytest.raises(RuntimeError):
        run(service.delete(7))

    file_repository.get.assert_not_called()


def test_delete_keeps_the_row_when_the_file_is_missing(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(
        return_value=Save(id=7, name="Boss", path="7-Boss")
    )
    file_repository.delete = AsyncMock(return_value=False)

    assert run(service.delete(7)) is False

    file_repository.get.assert_not_called()
    save_repository.delete.assert_not_called()


def test_players_of_reads_sql_only(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(
        return_value=Save(id=7, name="Boss", path="7-Boss", id_player_1=1, id_player_2=2)
    )

    assert run(service.players_of(7)) == (1, 2)

    file_repository.get.assert_not_called()


def test_players_of_unknown_save(
    service: SaveService,
    save_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(return_value=None)

    assert run(service.players_of(7)) is None


def test_delete_returns_false_when_file_delete_fails(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(
        return_value=Save(id=7, name="Boss", path="7-Boss")
    )
    file_repository.get = AsyncMock(
        return_value=FileEntity(path="7-Boss", data="data")
    )
    file_repository.delete = AsyncMock(return_value=False)

    assert run(service.delete(7)) is False

    file_repository.delete.assert_awaited_once_with("7-Boss")
    save_repository.delete.assert_not_called()


def test_delete_deletes_file_then_save(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get = AsyncMock(
        return_value=Save(id=7, name="Boss", path="7-Boss")
    )
    file_repository.get = AsyncMock(
        return_value=FileEntity(path="7-Boss", data="data")
    )
    file_repository.delete = AsyncMock(return_value=True)
    save_repository.delete = AsyncMock(return_value=True)

    assert run(service.delete(7)) is True

    file_repository.delete.assert_awaited_once_with("7-Boss")
    save_repository.delete.assert_awaited_once_with(7)


def test_delete_for_player_removes_every_shared_or_solo_save(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    saves = [
        Save(id=7, name="Solo", path="solo"),
        Save(id=8, name="Co-op", path="coop", id_player_1=1, id_player_2=2),
    ]
    save_repository.get_for_player = AsyncMock(return_value=saves)
    save_repository.get = AsyncMock(side_effect=saves)
    save_repository.delete = AsyncMock(return_value=True)
    file_repository.delete = AsyncMock(return_value=True)

    run(service.delete_for_player(2))

    assert file_repository.delete.await_args_list[0].args == ("solo",)
    assert file_repository.delete.await_args_list[1].args == ("coop",)


def test_purge_crashes_deletes_old_crash_files_and_rows(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    crashes = [
        Save(id=8, name="Boss", path="saves/crash_alice_8.json", is_crash=True),
        Save(id=9, name="Boss", path="saves/crash_bob_9.json", is_crash=True),
    ]
    save_repository.get_crashes_before = AsyncMock(return_value=crashes)
    save_repository.delete = AsyncMock(return_value=True)
    file_repository.delete = AsyncMock(return_value=True)

    before = datetime.now(UTC)
    assert run(service.purge_crashes(timedelta(days=7))) == 2

    limit = save_repository.get_crashes_before.await_args.args[0]
    assert before - timedelta(days=7) <= limit <= datetime.now(UTC) - timedelta(days=7)
    assert [c.args[0] for c in file_repository.delete.await_args_list] == [
        "saves/crash_alice_8.json",
        "saves/crash_bob_9.json",
    ]
    assert [c.args[0] for c in save_repository.delete.await_args_list] == [8, 9]


def test_purge_crashes_deletes_the_row_when_the_file_is_missing(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    crash = Save(id=8, name="Boss", path="saves/crash_alice_8.json", is_crash=True)
    save_repository.get_crashes_before = AsyncMock(return_value=[crash])
    save_repository.delete = AsyncMock(return_value=True)
    file_repository.delete = AsyncMock(return_value=False)

    assert run(service.purge_crashes(timedelta(days=7))) == 1

    save_repository.delete.assert_awaited_once_with(8)


def test_purge_crashes_without_old_crash_deletes_nothing(
    service: SaveService,
    save_repository: MagicMock,
    file_repository: MagicMock,
) -> None:
    save_repository.get_crashes_before = AsyncMock(return_value=[])
    save_repository.delete = AsyncMock()
    file_repository.delete = AsyncMock()

    assert run(service.purge_crashes(timedelta(days=7))) == 0

    file_repository.delete.assert_not_called()
    save_repository.delete.assert_not_called()
