import pytest
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.models.entities.playerType.Player_base import PlayerBase


def create_map(
    width: int = 5, height: int = 5, walkable: bool = True, entity_range: int = 3
) -> Map:
    tiles = [
        [
            Tile(
                walkable=walkable,
                spawn_monster=(row == 1 and col == 1),
                spawn_player=False,
            )
            for col in range(width)
        ]
        for row in range(height)
    ]
    monster = Monster(
        hp=10,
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
        hp=10,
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
    game_map.grid.tiles[1][2] = Tile(
        walkable=False, spawn_monster=False, spawn_player=False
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


def test_is_valid_movement_uses_player_move_total(verif_manager: VerifManager):
    game_map = create_map()
    player = PlayerBase(
        hp=10,
        max_hp=10,
        move=2,
        attack=2,
        defense=2,
        range=3,
        posx=1,
        posy=1,
        move_total=4,
        attack_total=2,
        defense_total=2,
    )
    game_map.players.append(player)

    assert verif_manager.is_valid_movement(player, 3, 1, game_map) is True


def test_is_valid_movement_rejects_non_walkable_target_tile(verif_manager: VerifManager):
    game_map = create_map()
    game_map.grid.tiles[1][2] = Tile(
        walkable=False, spawn_monster=False, spawn_player=False
    )
    entity = game_map.monsters[0]

    assert verif_manager.is_valid_movement(entity, 2, 1, game_map) is False


def test_is_valid_movement_rejects_occupied_target_tile(verif_manager: VerifManager):
    game_map = create_map()
    entity = game_map.monsters[0]
    game_map.monsters.append(create_entity(2, 1))

    assert verif_manager.is_valid_movement(entity, 2, 1, game_map) is False


@pytest.mark.parametrize("position", [(-1, 1), (5, 1), (1, -1), (1, 5)])
def test_is_valid_movement_rejects_position_outside_map(
    verif_manager: VerifManager, position: tuple[int, int]
):
    game_map = create_map()
    entity = game_map.monsters[0]

    assert verif_manager.is_valid_movement(entity, *position, game_map) is False

def test_is_in_range_uses_the_range_of_the_turn_of_a_player(verif_manager: VerifManager):
    game_map = create_map()
    player = PlayerBase(6, 6, 1, 1, 1, 2, 0, 0, 1, 1, 1)
    target = create_entity(2, 0)  # 4 away: out of the base range 2
    assert verif_manager.is_in_range(player, target, game_map) is False

    player.range_total = 4  # the ranger's skill

    assert verif_manager.is_in_range(player, target, game_map) is True


def test_a_dead_player_does_not_block_a_tile(verif_manager: VerifManager):
    """A dead player is a spectator until the next level: the others walk on its tile."""
    game_map = create_map()
    dead = PlayerBase(0, 6, 1, 1, 1, 1, 2, 1, 1, 1, 1)
    walker = PlayerBase(6, 6, 2, 1, 1, 1, 3, 1, 2, 1, 1)
    game_map.players.extend([dead, walker])

    assert verif_manager.is_valid_movement(walker, 2, 1, game_map) is True
    assert (2, 1) in verif_manager.reachable_tiles(walker, game_map)
