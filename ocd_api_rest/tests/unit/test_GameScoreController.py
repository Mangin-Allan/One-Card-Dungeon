import asyncio
from collections.abc import Coroutine
from datetime import UTC, datetime
from typing import Any, TypeVar
from unittest.mock import AsyncMock, MagicMock

import pytest
from ocd_api_rest.controllers.GameScoreController import GameScoreController
from ocd_api_rest.dtos.GameScoreDTOIn import GameScoreDTOIn
from ocd_api_rest.dtos.GameScoreDTOOut import GameScoreDTOOut
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

T = TypeVar("T")
ME = 1


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock_service = MagicMock()
    monkeypatch.setattr(GameScoreController, "_service", mock_service)
    return mock_service


def make_output(player1: int | None = ME, player2: int | None = 2) -> GameScoreDTOOut:
    return GameScoreDTOOut(
        id=7,
        score=1200,
        date=datetime(2026, 11, 20, tzinfo=UTC),
        player1=player1,
        player2=player2,
    )


def make_input() -> GameScoreDTOIn:
    return GameScoreDTOIn(
        score=1200,
        date=datetime(2026, 11, 20, tzinfo=UTC),
        player1=99,
        player2=2,
    )


def test_get_requires_ownership(service: MagicMock) -> None:
    score = make_output()
    service.get = AsyncMock(return_value=score)

    assert run(GameScoreController.get(7, ME)) == score
    service.get.assert_awaited_once_with(7)


def test_get_all_forwards_app_filters(service: MagicMock) -> None:
    page = ResponcePage[GameScoreDTOOut](page=1, total_page=1, data=[])
    service.getAll = AsyncMock(return_value=page)
    filters = FilterOption(page=2, count=5)

    assert run(GameScoreController.getAll(ME, filters)) == page

    sent: FilterOption = service.getAll.await_args.args[0]
    assert sent.page == 2
    assert sent.count == 5
    assert sent is filters


def test_create_forces_player1_to_authenticated_player(
    service: MagicMock,
) -> None:
    output = make_output()
    service.create = AsyncMock(return_value=output)

    assert run(GameScoreController.create(make_input(), ME)) == output

    sent: GameScoreDTOIn = service.create.await_args.args[0]
    assert sent.player1 == ME
    assert sent.player2 == 2


def test_update_checks_ownership_and_forces_player1(service: MagicMock) -> None:
    output = make_output()
    service.players_of = AsyncMock(return_value=(ME, 2))
    service.update = AsyncMock(return_value=output)

    assert run(GameScoreController.update(7, make_input(), ME)) == output

    sent_id, sent = service.update.await_args.args
    assert sent_id == 7
    assert sent.player1 == ME


def test_delete_checks_ownership(service: MagicMock) -> None:
    service.players_of = AsyncMock(return_value=(5, ME))
    service.delete = AsyncMock(return_value=True)

    assert run(GameScoreController.delete(7, ME)) is True
    service.delete.assert_awaited_once_with(7)


def test_get_allows_reading_another_players_score(service: MagicMock) -> None:
    service.get = AsyncMock(return_value=make_output(player1=5, player2=6))

    assert run(GameScoreController.get(7, ME)) == make_output(player1=5, player2=6)
