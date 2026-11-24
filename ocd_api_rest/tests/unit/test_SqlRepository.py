# pyright: reportPrivateUsage=false

import asyncio
from collections.abc import Coroutine
from typing import Any, ClassVar, TypeVar
from unittest.mock import MagicMock

import pytest
from ocd_api_rest.repositorys.SqlRepository import SqlRepository
from ocd_api_rest.shared.FilterOption import FilterCondition, FilterGroup, FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage
from sqlmodel import Field, SQLModel


class SampleRecord(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    missing: str | None = None


class SampleRepository(SqlRepository[SampleRecord]):
    _FIELD_NAMES: ClassVar = {"id", "name"}

    @property
    def model(self) -> type[SampleRecord]:
        return SampleRecord


T = TypeVar("T")


def run(coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


@pytest.fixture
def session() -> MagicMock:
    return MagicMock()


@pytest.fixture
def repository(session: MagicMock) -> SampleRepository:
    return SampleRepository(session=session)


def configure_page_results(
    session: MagicMock,
    total: int,
    records: list[SampleRecord],
) -> None:
    count_result = MagicMock()
    count_result.one.return_value = total
    page_result = MagicMock()
    page_result.all.return_value = records
    session.exec.side_effect = [count_result, page_result]


def test_get_field_returns_authorized_field(repository: SampleRepository) -> None:
    assert repository._get_field("name") is SampleRecord.name


def test_get_field_rejects_field_outside_allowlist(
    repository: SampleRepository,
) -> None:
    with pytest.raises(
        ValueError,
        match="Unknown SampleRecord filter or order field: secret",
    ):
        repository._get_field("secret")


def test_get_field_rejects_allowlisted_but_missing_attribute(
    repository: SampleRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        SampleRepository,
        "_FIELD_NAMES",
        {"missing_attribute"},
    )

    with pytest.raises(
        ValueError,
        match="Unknown SampleRecord filter or order field: missing_attribute",
    ):
        repository._get_field("missing_attribute")


def test_convert_filter_value_defaults_to_string(
    repository: SampleRepository,
) -> None:
    assert repository._convert_filter_value("name", "42") == "42"


def test_build_condition_returns_none_without_expression(
    repository: SampleRepository,
) -> None:
    assert repository._build_condition(None) is None


def test_build_condition_builds_equality_expression(
    repository: SampleRepository,
) -> None:
    expression = FilterCondition(field="name", value="Alpha")

    condition = repository._build_condition(expression)

    assert condition is not None
    assert "samplerecord.name" in str(condition)


def test_build_condition_matches_an_empty_field_with_none(
    repository: SampleRepository,
) -> None:
    condition = repository._build_condition(FilterCondition(field="name", value=None))

    assert condition is not None
    assert str(condition) == "samplerecord.name IS NULL"


def test_build_condition_builds_nested_and_expression(
    repository: SampleRepository,
) -> None:
    expression = FilterGroup(
        operator="AND",
        conditions=[
            FilterCondition(field="name", value="Alpha"),
            FilterGroup(
                operator="OR",
                conditions=[
                    FilterCondition(field="id", value="1"),
                    FilterCondition(field="id", value="2"),
                ],
            ),
        ],
    )

    condition = repository._build_condition(expression)

    assert condition is not None
    sql = str(condition)
    assert "AND" in sql
    assert "OR" in sql


def test_build_condition_ignores_empty_expression(
    repository: SampleRepository,
) -> None:
    expression = FilterGroup.model_construct(operator="AND", conditions=[])

    condition = repository._build_condition(expression)

    assert condition is None


def test_build_condition_ignores_empty_nested_group(
    repository: SampleRepository,
) -> None:
    empty = FilterGroup.model_construct(operator="OR", conditions=[])
    expression = FilterGroup(
        operator="AND",
        conditions=[
            empty,
            FilterCondition(field="name", value="A"),
        ],
    )

    condition = repository._build_condition(expression)

    assert condition is not None
    assert "samplerecord.name" in str(condition)


def test_get_all_returns_empty_first_page(
    repository: SampleRepository,
    session: MagicMock,
) -> None:
    configure_page_results(session, 0, [])
    filters = FilterOption(page=1, count=10)

    result = run(repository.getAll(filters))

    assert isinstance(result, ResponcePage)
    assert result.data == []
    assert result.page == 1
    assert result.total_page == 0


def test_get_all_propagates_count_error(
    repository: SampleRepository,
    session: MagicMock,
) -> None:
    session.exec.side_effect = RuntimeError("database unavailable")

    with pytest.raises(RuntimeError, match="database unavailable"):
        run(repository.getAll(FilterOption(page=1, count=10)))


@pytest.mark.parametrize(
    ("total", "count", "expected_total_page"),
    [
        (1, 10, 1),
        (10, 5, 2),
        (11, 5, 3),
        (21, 5, 5),
    ],
)
def test_get_all_calculates_partial_and_exact_page_counts(
    repository: SampleRepository,
    session: MagicMock,
    total: int,
    count: int,
    expected_total_page: int,
) -> None:
    configure_page_results(session, total, [])

    result = run(repository.getAll(FilterOption(page=1, count=count)))

    assert result.total_page == expected_total_page


def test_get_all_returns_filtered_page_and_calculates_page_count(
    repository: SampleRepository,
    session: MagicMock,
) -> None:
    records = [SampleRecord(id=1, name="A"), SampleRecord(id=2, name="B")]
    configure_page_results(session, 21, records)
    filters = FilterOption(
        filters=FilterCondition(field="name", value="A"),
        order={"name": "ASC", "id": "DEC"},
        page=2,
        count=5,
    )

    result = run(repository.getAll(filters))

    assert result.data == records
    assert result.page == 2
    assert result.total_page == 5
    assert session.exec.call_count == 2

    count_statement = session.exec.call_args_list[0].args[0]
    data_statement = session.exec.call_args_list[1].args[0]
    assert "WHERE" in str(count_statement)
    assert "ORDER BY" in str(data_statement)
    assert "LIMIT" in str(data_statement)
    assert "OFFSET" in str(data_statement)


@pytest.mark.parametrize(
    "filters",
    [
        FilterOption(
            filters=FilterGroup(
                operator="AND",
                conditions=[
                    FilterCondition(field="name", value="A"),
                    FilterCondition(field="unknown", value="B"),
                ],
            ),
            page=1,
            count=10,
        ),
        FilterOption(order={"unknown": "ASC"}, page=1, count=10),
    ],
)
def test_get_all_rejects_unknown_filter_or_order_field(
    repository: SampleRepository,
    session: MagicMock,
    filters: FilterOption,
) -> None:
    with pytest.raises(ValueError, match="Unknown SampleRecord"):
        run(repository.getAll(filters))

    session.exec.assert_not_called()


def test_get_all_rejects_zero_count_from_filter_model(
    repository: SampleRepository,
) -> None:
    with pytest.raises(ValueError):
        FilterOption(page=1, count=0)


def test_get_all_rejects_zero_page_from_filter_model(
    repository: SampleRepository,
) -> None:
    with pytest.raises(ValueError):
        FilterOption(page=0, count=10)
