"""Pydantic models describing conditions, groups, and pagination."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FilterCondition(BaseModel):
    """One equality condition applied to a model field.

    Attributes:
        field (str): Name of a field authorized by the concrete repository.
        value (str | None): Value used for the equality comparison. Integer fields are
            converted by the concrete repository before the SQL query is built.
            ``None`` matches an empty field (``IS NULL``), e.g. a save without player 2.
    """

    field: str
    value: str | None


class FilterGroup(BaseModel):
    """A logical group combining conditions or nested groups.

    Attributes:
        operator (Literal["AND", "OR"]): Logical operator used between children.
        conditions (list[FilterCondition | FilterGroup]): Conditions or nested
            groups to combine. It must not be empty.
    """

    operator: Literal["AND", "OR"]
    conditions: list[FilterCondition | FilterGroup] = Field(min_length=1)


class FilterOption(BaseModel):
    """Filtering, logical grouping, ordering and pagination options.

    A group can contain conditions or other groups, which allows expressions
    such as ``(id_player_1 = 1 OR id_player_2 = 1) AND name = "save"``.

    Attributes:
        filters (FilterCondition | FilterGroup | None): Optional condition or
            logical group. ``None`` means no filter.
        order (dict[str, Literal["ASC", "DEC"]]): Ordered mapping of field names
            to ``"ASC"`` or ``"DEC"``.
            The insertion order defines the SQL ordering priority.
        page (int): One-based page number. It must be greater than or equal to 1.
        count (int): Maximum number of items on the page. It must be greater than
            or equal to 1.
    """

    filters: FilterCondition | FilterGroup | None = None
    order: dict[str, Literal["ASC", "DEC"]] = Field(default_factory=dict)
    page: int = Field(ge=1, default=1)
    count: int = Field(ge=1, default=10)
