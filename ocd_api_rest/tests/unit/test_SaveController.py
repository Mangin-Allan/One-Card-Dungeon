import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from ocd_api_rest.controllers.SaveController import SaveController
from ocd_api_rest.dtos.SaveDTOIn import SaveDTOIn
from ocd_api_rest.dtos.SaveDTOOut import SaveDTOOut
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock_service = MagicMock()
    monkeypatch.setattr(SaveController, "_service", mock_service)
    return mock_service


@pytest.fixture
def save_input() -> SaveDTOIn:
    return SaveDTOIn(name="Boss", player1=1, player2=2, data='{"level": 3}')


@pytest.fixture
def save_output() -> SaveDTOOut:
    return SaveDTOOut(
        id=7,
        name="Boss",
        player1=1,
        player2=2,
        data='{"level": 3}',
    )


def test_get_delegates_to_service(
    service: MagicMock, save_output: SaveDTOOut
) -> None:
    service.get = AsyncMock(return_value=save_output)

    assert run(SaveController.get(7)) == save_output

    service.get.assert_awaited_once_with(7)


def test_get_all_delegates_to_service(service: MagicMock) -> None:
    filters = FilterOption(page=1, count=10)
    page: ResponcePage[Any] = ResponcePage(page=1, total_page=1, data=[])
    service.getAll = AsyncMock(return_value=page)

    assert run(SaveController.getAll(filters)) == page

    service.getAll.assert_awaited_once_with(filters)


def test_create_delegates_to_service(
    service: MagicMock,
    save_input: SaveDTOIn,
    save_output: SaveDTOOut,
) -> None:
    service.create = AsyncMock(return_value=save_output)

    assert run(SaveController.create(save_input)) == save_output

    service.create.assert_awaited_once_with(save_input)


def test_update_delegates_to_service(
    service: MagicMock,
    save_input: SaveDTOIn,
    save_output: SaveDTOOut,
) -> None:
    service.update = AsyncMock(return_value=save_output)

    assert run(SaveController.update(7, save_input)) == save_output

    service.update.assert_awaited_once_with(7, save_input)


def test_delete_delegates_to_service(service: MagicMock) -> None:
    service.delete = AsyncMock(return_value=True)

    assert run(SaveController.delete(7)) is True

    service.delete.assert_awaited_once_with(7)


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("get", (7,)),
        ("getAll", (FilterOption(page=1, count=10),)),
        ("create", (SaveDTOIn(name="Boss", player1=1, player2=2, data="data"),)),
        (
            "update",
            (7, SaveDTOIn(name="Boss", player1=1, player2=2, data="data")),
        ),
        ("delete", (7,)),
    ],
)
def test_none_result_returns_not_found(
    service: MagicMock, method: str, args: tuple[object, ...]
) -> None:
    service_method = AsyncMock(return_value=None)
    setattr(service, method, service_method)

    with pytest.raises(HTTPException) as exception:
        run(getattr(SaveController, method)(*args))

    assert exception.value.status_code == 404


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("get", (7,)),
        ("getAll", (FilterOption(page=1, count=10),)),
        ("create", (SaveDTOIn(name="Boss", player1=1, player2=2, data="data"),)),
        (
            "update",
            (7, SaveDTOIn(name="Boss", player1=1, player2=2, data="data")),
        ),
        ("delete", (7,)),
    ],
)
def test_value_error_returns_bad_request(
    service: MagicMock, method: str, args: tuple[object, ...]
) -> None:
    setattr(service, method, AsyncMock(side_effect=ValueError("invalid save")))

    with pytest.raises(HTTPException) as exception:
        run(getattr(SaveController, method)(*args))

    assert exception.value.status_code == 400
    assert exception.value.detail == "invalid save"


# note : on fait passer dirrectement les erreur à fastapi ? il les affiche dans les logs et donne une 500 dans tout les cas
# def test_unexpected_error_returns_internal_server_error(service: MagicMock) -> None:
#     service.get = AsyncMock(side_effect=RuntimeError("database unavailable"))

#     with pytest.raises(HTTPException) as exception:
#         run(SaveController.get(7))

#     assert exception.value.status_code == 500
