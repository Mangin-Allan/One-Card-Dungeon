"""Shared SQL repository for filterable SQLModel models."""

from __future__ import annotations

from abc import ABC, abstractmethod
from math import ceil
from typing import Any, ClassVar, Generic, TypeVar

from ocd_api_rest.shared.FilterOption import FilterCondition, FilterGroup, FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage
from ocd_api_rest.shared.SqlEngine import SqlEngine
from sqlalchemy import and_, asc, desc, func, or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import Session, SQLModel, select

ModelT = TypeVar("ModelT", bound=SQLModel)


class SqlRepository(ABC, Generic[ModelT]):
    """Reusable SQLModel implementation for filtered and paginated collections.

    Subclasses must define ``model`` and ``_FIELD_NAMES``. They can override
    ``_convert_filter_value`` to convert string input into model field types.

    This class only implements SQL collection querying. It does not implement
    ``IRepo`` and therefore does not impose that interface on non-SQL
    repositories.

    Attributes:
        _FIELD_NAMES (set[str]): Model fields allowed in filters and ordering.
        session (Session): SQLModel session used to execute queries.
    """

    _FIELD_NAMES: ClassVar[set[str]]
    session: Session

    def __init__(self, session: Session | None = None) -> None:
        """Uses the supplied session or obtains one from ``SqlEngine``.

        Args:
            session (Session | None): Injected SQLModel session for tests or processing,
                or ``None`` to obtain the one from ``SqlEngine``.

        Returns:
            None: The repository instance is initialized without a return value.
        """
        if session is None:
            self.session = SqlEngine.getSession()
        else:
            self.session = session

    @property
    @abstractmethod
    def model(self) -> type[ModelT]:
        """Returns the SQLModel handled by the repository.

        Returns:
            type[ModelT]: SQLModel class managed by the concrete implementation.
        """

    async def getAll(self, filters: FilterOption) -> ResponcePage[ModelT]:
        """Returns one filtered, ordered, and paginated page.

        Args:
            filters (FilterOption): Filter tree, ordering, page number, and page size.

        The filter tree is converted to a SQLAlchemy boolean expression:
        conditions use equality, ``AND`` groups use intersection, and ``OR``
        groups use union. No filter means that every row is selected.

        Raises:
            ValueError: If a filter or ordering field is not authorized, or
                if a concrete repository cannot convert a supplied value.

        Returns:
            ResponcePage[ModelT]: Page containing the requested rows, requested
                page number, and total number of pages.
        """
        statement = select(self.model)
        condition = self._build_condition(filters.filters)
        if condition is not None:
            statement = statement.where(condition)

        for key, direction in filters.order.items():
            field = self._get_field(key)
            statement = statement.order_by(
                asc(field) if direction == "ASC" else desc(field)
            )

        count_statement = select(func.count()).select_from(self.model)
        if condition is not None:
            count_statement = count_statement.where(condition)
        try:
            total = self.session.exec(count_statement).one()
            total_page = ceil(total / filters.count)
            statement = statement.offset(
                (filters.page - 1) * filters.count
            ).limit(filters.count)

            return ResponcePage[ModelT](
                data=list(self.session.exec(statement).all()),
                page=filters.page,
                total_page=total_page,
            )
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def _build_condition(
        self, expression: FilterCondition | FilterGroup | None
    ) -> ColumnElement[bool] | None:
        """Recursively transforms a Pydantic condition into a SQL expression.

        Args:
            expression (FilterCondition | FilterGroup | None): Condition, logical
                group, or absence of a filter.

        Returns:
            ColumnElement[bool] | None: Combined SQLAlchemy expression, or
                ``None`` when no filter exists.

        Raises:
            ValueError: If a field or value is not allowed or valid.
        """
        if expression is None:
            return None
        if isinstance(expression, FilterCondition):
            field = self._get_field(expression.field)
            if expression.value is None:
                return field.is_(None)
            return field == self._convert_filter_value(
                expression.field, expression.value
            )

        conditions = [
            condition
            for item in expression.conditions
            if (condition := self._build_condition(item)) is not None
        ]
        if not conditions:
            return None
        if expression.operator == "AND":
            return and_(*conditions)
        return or_(*conditions)

    def _get_field(self, key: str) -> Any:
        """Checks and returns the model's allowed attribute.

        Args:
            key (str): Name of the requested field.

        Returns:
            Any: SQLAlchemy column corresponding to the field.

        Raises:
            ValueError: If the field is not listed in ``_FIELD_NAMES``.
        """
        if key not in self._FIELD_NAMES:
            raise ValueError(f"Unknown {self.model.__name__} filter or order field: {key}")
        field = getattr(self.model, key, None)
        if field is None:
            raise ValueError(f"Unknown {self.model.__name__} filter or order field: {key}")
        return field

    def _convert_filter_value(self, key: str, value: str) -> str | int | bool:
        """Converts a text value; repositories may specialize this method.

        Args:
            key (str): Name of the field associated with the value.
            value (str): Textual value received before query construction.

        Returns:
            str | int | bool: Unchanged value by default; a concrete implementation
                may convert it.
        """
        return value
