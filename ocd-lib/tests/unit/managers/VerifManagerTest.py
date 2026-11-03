from unittest.mock import MagicMock
import pytest
from managers.VerifManager import VerifManager


def create_map(width: int = 5, height: int = 5, walkable: bool = True):
    game_map = MagicMock()
    game_map.grid.tiles = [
        [
            MagicMock(getWalkable=MagicMock(return_value=walkable))
            for _ in range(width)
        ]
        for _ in range(height)
    ]
    return game_map


@pytest.fixture
def verif_manager():
    return VerifManager()


@pytest.mark.parametrize(
    ("origin", "target"),
    [
        ((1, 1), (2, 1)),
        ((1, 1), (1, 2)),
    ],
)
def test_is_in_range_for_adjacent_tiles(verif_manager, origin, target):
    game_map = create_map()

    assert verif_manager.is_in_range(*origin, *target, game_map) is True


def test_is_in_range_for_diagonal_tiles(verif_manager):
    game_map = create_map()

    assert verif_manager.is_in_range(1, 1, 2, 2, game_map) is True


def test_is_in_range_accepts_distance_equal_to_entity_range(verif_manager):
    game_map = create_map()

    assert verif_manager.is_in_range(1, 1, 3, 1, game_map) is True


@pytest.mark.parametrize(
    ("origin", "target"),
    [
        ((1, 1), (4, 1)),
        ((1, 1), (3, 3)),
    ],
)
def test_is_in_range_rejects_distance_greater_than_entity_range(
    verif_manager, origin, target
):
    game_map = create_map()

    assert verif_manager.is_in_range(*origin, *target, game_map) is False


def test_is_in_range_rejects_blocked_line_of_sight(verif_manager):
    game_map = create_map()
    game_map.grid.tiles[1][2].getWalkable.return_value = False

    assert verif_manager.is_in_range(1, 1, 3, 1, game_map) is False