import pytest
from src.managers.VerifManager import VerifManager
from src.models.board.Grid import Grid
from src.models.board.Map import Map
from src.models.board.Tile import Tile
from src.models.entities.Monster import Monster


def create_map(
    width: int = 5, height: int = 5, walkable: bool = True, entity_range: int = 3
) -> Map:
    tiles = [
        [
            Tile(
                walkable=walkable,
                spawnMonster=(row == 1 and col == 1),
                spawnPlayer=False,
            )
            for col in range(width)
        ]
        for row in range(height)
    ]
    monster = Monster(
        pv=10,
        move=2,
        attack=2,
        defense=2,
        range=entity_range,
        posx=0,
        posy=0,
        name="Test monster",
    )
    return Map(grid=Grid(tiles=tiles, monster=monster), players=[])


def create_entity(posx: int, posy: int) -> Monster:
    return Monster(
        pv=10,
        move=2,
        attack=2,
        defense=2,
        range=3,
        posx=posx,
        posy=posy,
        name="Target monster",
    )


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

### test is_in_range ###

def test_is_in_range_for_adjacent_tiles(verif_manager: VerifManager, origin: tuple[int, int], target: tuple[int, int]):
    game_map = create_map()
    entity1 = game_map.monsters[0]
    entity2 = create_entity(*target)

    entity1.posx, entity1.posy = origin
    assert verif_manager.is_in_range(entity1, entity2, game_map) is True


def test_is_in_range_for_diagonal_tiles(verif_manager: VerifManager):
    game_map = create_map()
    entity1 = game_map.monsters[0]
    entity2 = create_entity(2, 2)

    assert verif_manager.is_in_range(entity1, entity2, game_map) is True


def test_is_in_range_accepts_distance_equal_to_entity_range(verif_manager: VerifManager):
    game_map = create_map()
    entity1 = game_map.monsters[0]
    entity2 = create_entity(2, 2)

    entity1.range = 3
    assert verif_manager.is_in_range(entity1, entity2, game_map) is True


@pytest.mark.parametrize(
    ("origin", "target"),
    [
        ((1, 1), (3, 1)),
        ((1, 1), (3, 3)),
    ],
)
def test_is_in_range_rejects_distance_greater_than_entity_range(
    verif_manager: VerifManager, origin: tuple[int, int], target: tuple[int, int]
):
    game_map = create_map()
    entity1 = game_map.monsters[0]
    entity2 = create_entity(*target)

    entity1.posx, entity1.posy = origin
    assert verif_manager.is_in_range(entity1, entity2, game_map) is False


def test_is_in_range_rejects_blocked_line_of_sight(verif_manager: VerifManager):
    game_map = create_map(entity_range=4)
    game_map.grid.tiles[2][1] = Tile(
        walkable=False, spawnMonster=False, spawnPlayer=False
    )
    entity1 = game_map.monsters[0]
    entity2 = create_entity(3, 1)

    assert verif_manager.is_in_range(entity1, entity2, game_map) is False

### test is_valid_movement ###


def test_is_valid_movement_accepts_walkable_adjacent_tile(verif_manager: VerifManager):
    game_map = create_map()
    entity = game_map.monsters[0]

    assert verif_manager.is_valid_movement(entity, 2, 1, game_map) is True


def test_is_valid_movement_rejects_diagonal_tile_outside_move_range(verif_manager: VerifManager):
    game_map = create_map()
    entity = game_map.monsters[0]

    assert verif_manager.is_valid_movement(entity, 2, 2, game_map) is False


def test_is_valid_movement_accepts_position_at_move_range_limit(verif_manager: VerifManager):
    game_map = create_map()
    entity = game_map.monsters[0]
    entity.move = 4

    assert verif_manager.is_valid_movement(entity, 3, 1, game_map) is True


def test_is_valid_movement_rejects_non_walkable_target_tile(verif_manager: VerifManager):
    game_map = create_map()
    game_map.grid.tiles[2][1] = Tile(
        walkable=False, spawnMonster=False, spawnPlayer=False
    )
    entity = game_map.monsters[0]

    assert verif_manager.is_valid_movement(entity, 2, 1, game_map) is False


@pytest.mark.parametrize("position", [(-1, 1), (5, 1), (1, -1), (1, 5)])
def test_is_valid_movement_rejects_position_outside_map(
    verif_manager: VerifManager, position: tuple[int, int]
):
    game_map = create_map()
    entity = game_map.monsters[0]

    assert verif_manager.is_valid_movement(entity, *position, game_map) is False