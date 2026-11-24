import asyncio
from collections.abc import Coroutine
from datetime import UTC, datetime
from typing import Any, TypeVar
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from ocd_api_rest.controllers.SaveController import SaveController
from ocd_api_rest.dtos.SaveDTOIn import SaveDTOIn
from ocd_api_rest.dtos.SaveDTOOut import SaveDTOOut
from ocd_api_rest.shared.FilterOption import FilterCondition, FilterGroup, FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

T = TypeVar("T")

# The player of the token in every test.
ME = 1


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock_service = MagicMock()
    monkeypatch.setattr(SaveController, "_service", mock_service)
    return mock_service


@pytest.fixture
def save_input() -> SaveDTOIn:
    return SaveDTOIn(name="Boss", id_player_1=99, id_player_2=2, data='{"level": 3}')


def make_output(id_player_1: int | None = ME, id_player_2: int | None = 2) -> SaveDTOOut:
    return SaveDTOOut(
        id=7,
        name="Boss",
        id_player_1=id_player_1,
        id_player_2=id_player_2,
        data='{"level": 3}',
        saved_at=datetime(2026, 11, 20, tzinfo=UTC),
    )


@pytest.fixture
def save_output() -> SaveDTOOut:
    return make_output()


def test_get_delegates_to_service(
    service: MagicMock, save_output: SaveDTOOut
) -> None:
    service.get = AsyncMock(return_value=save_output)

    assert run(SaveController.get(7, ME)) == save_output

    service.get.assert_awaited_once_with(7)


def test_id_player_2_can_read_the_save(service: MagicMock) -> None:
    save = make_output(id_player_1=5, id_player_2=ME)
    service.get = AsyncMock(return_value=save)

    assert run(SaveController.get(7, ME)) == save


def test_get_all_only_lists_the_saves_of_the_player(service: MagicMock) -> None:
    page: ResponcePage[Any] = ResponcePage(page=1, total_page=1, data=[])
    service.getAll = AsyncMock(return_value=page)

    assert run(SaveController.getAll(ME, FilterOption(page=2, count=5))) == page

    sent: FilterOption = service.getAll.await_args.args[0]
    assert sent.page == 2
    assert sent.count == 5
    assert sent.filters == FilterGroup(
        operator="OR",
        conditions=[
            FilterCondition(field="id_player_1", value="1"),
            FilterCondition(field="id_player_2", value="1"),
        ],
    )


def test_get_all_keeps_the_client_filters(service: MagicMock) -> None:
    service.getAll = AsyncMock(
        return_value=ResponcePage[SaveDTOOut](page=1, total_page=0, data=[])
    )
    by_name = FilterCondition(field="name", value="Boss")

    run(SaveController.getAll(ME, FilterOption(filters=by_name)))

    sent: FilterOption = service.getAll.await_args.args[0]
    assert isinstance(sent.filters, FilterGroup)
    assert sent.filters.operator == "AND"
    assert sent.filters.conditions[1] == by_name


def test_get_all_without_filters_uses_defaults(service: MagicMock) -> None:
    service.getAll = AsyncMock(
        return_value=ResponcePage[SaveDTOOut](page=1, total_page=0, data=[])
    )

    run(SaveController.getAll(ME))

    sent: FilterOption = service.getAll.await_args.args[0]
    assert sent.page == 1
    assert isinstance(sent.filters, FilterGroup)


def test_create_forces_id_player_1_to_the_player_of_the_token(
    service: MagicMock,
    save_input: SaveDTOIn,
    save_output: SaveDTOOut,
) -> None:
    service.create = AsyncMock(return_value=save_output)

    assert run(SaveController.create(save_input, ME)) == save_output

    sent: SaveDTOIn = service.create.await_args.args[0]
    assert sent.id_player_1 == ME
    assert sent.id_player_2 == 2


def test_update_forces_id_player_1_to_the_player_of_the_token(
    service: MagicMock,
    save_input: SaveDTOIn,
    save_output: SaveDTOOut,
) -> None:
    service.players_of = AsyncMock(return_value=(ME, 2))
    service.update = AsyncMock(return_value=save_output)

    assert run(SaveController.update(7, save_input, ME)) == save_output

    sent_id, sent = service.update.await_args.args
    assert sent_id == 7
    assert sent.id_player_1 == ME
    service.get.assert_not_called()


def test_crash_save_keeps_a_base_save_of_the_player(
    service: MagicMock, save_output: SaveDTOOut
) -> None:
    service.players_of = AsyncMock(return_value=(ME, 2))
    service.create = AsyncMock(return_value=save_output)
    crash = SaveDTOIn(name="Boss", id_player_2=2, data="x", is_crash=True, id_base_save=7)

    run(SaveController.create(crash, ME))

    service.players_of.assert_awaited_once_with(7)
    sent: SaveDTOIn = service.create.await_args.args[0]
    assert sent.is_crash
    assert sent.id_base_save == 7


def test_crash_save_of_the_save_of_other_players_returns_not_found(service: MagicMock) -> None:
    service.players_of = AsyncMock(return_value=(5, 6))
    service.create = AsyncMock()
    crash = SaveDTOIn(name="Boss", data="x", is_crash=True, id_base_save=7)

    with pytest.raises(HTTPException) as error:
        run(SaveController.create(crash, ME))

    assert error.value.status_code == 404
    service.create.assert_not_called()


def test_a_normal_save_has_no_base_save(service: MagicMock, save_output: SaveDTOOut) -> None:
    service.players_of = AsyncMock()
    service.create = AsyncMock(return_value=save_output)

    run(SaveController.create(SaveDTOIn(name="Boss", data="x", id_base_save=7), ME))

    service.players_of.assert_not_called()
    sent: SaveDTOIn = service.create.await_args.args[0]
    assert sent.id_base_save is None


def test_delete_delegates_to_service(service: MagicMock) -> None:
    service.players_of = AsyncMock(return_value=(5, ME))
    service.delete = AsyncMock(return_value=True)

    assert run(SaveController.delete(7, ME)) is True

    service.delete.assert_awaited_once_with(7)
    service.get.assert_not_called()


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("get", (7, ME)),
        ("update", (7, SaveDTOIn(name="Boss", data="data"), ME)),
        ("delete", (7, ME)),
    ],
)
def test_the_save_of_other_players_returns_not_found(
    service: MagicMock, method: str, args: tuple[object, ...]
) -> None:
    service.get = AsyncMock(return_value=make_output(id_player_1=5, id_player_2=6))
    service.players_of = AsyncMock(return_value=(5, 6))
    service.update = AsyncMock()
    service.delete = AsyncMock()

    with pytest.raises(HTTPException) as exception:
        run(getattr(SaveController, method)(*args))

    assert exception.value.status_code == 404
    service.update.assert_not_awaited()
    service.delete.assert_not_awaited()


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("get", (7, ME)),
        ("getAll", (ME, FilterOption(page=1, count=10))),
        ("create", (SaveDTOIn(name="Boss", id_player_2=2, data="data"), ME)),
        ("update", (7, SaveDTOIn(name="Boss", id_player_2=2, data="data"), ME)),
        ("delete", (7, ME)),
    ],
)
def test_none_result_returns_not_found(
    service: MagicMock, method: str, args: tuple[object, ...]
) -> None:
    for name in ("get", "players_of", "getAll", "create", "update", "delete"):
        setattr(service, name, AsyncMock(return_value=None))

    with pytest.raises(HTTPException) as exception:
        run(getattr(SaveController, method)(*args))

    assert exception.value.status_code == 404


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("get", (7, ME)),
        ("getAll", (ME, FilterOption(page=1, count=10))),
        ("create", (SaveDTOIn(name="Boss", id_player_2=2, data="data"), ME)),
        ("update", (7, SaveDTOIn(name="Boss", id_player_2=2, data="data"), ME)),
        ("delete", (7, ME)),
    ],
)
def test_value_error_returns_bad_request(
    service: MagicMock, method: str, args: tuple[object, ...]
) -> None:
    service.get = AsyncMock(return_value=make_output())
    service.players_of = AsyncMock(return_value=(ME, 2))
    setattr(service, method, AsyncMock(side_effect=ValueError("invalid save")))

    with pytest.raises(HTTPException) as exception:
        run(getattr(SaveController, method)(*args))

    assert exception.value.status_code == 400
    assert exception.value.detail == "invalid save"
