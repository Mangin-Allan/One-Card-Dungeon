from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.interfaces.IGamer import IGamer
from ocd_lib.loaders.BoardLoader import BoardLoader
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Map import Map
from ocd_lib.savers.BoardSaver import BoardSaver
from pytest_mock import MockerFixture
from utils.ascii_map import make_grid, make_monster, make_player

LOSE_GRID = ["PM.", "...", "..."]  # the monster is next to the player
SAFE_GRID = ["P..", "...", "..M"]  # the monster is too far to hit with range 2


class NoAction(IAction):
    def execute(self, map: Map) -> None:
        return None


class KillMonsters(IAction):
    def execute(self, map: Map) -> None:
        for monster in map.monsters:
            monster.hp = 0


class TestActionError(IActionError):
    def get_info(self) -> str:
        return "test action error"


class FailingAction(IAction):
    def __init__(self, error: IActionError):
        self.error = error

    def execute(self, map: Map) -> None:
        raise self.error


class FakeGamer(IGamer):
    """A gamer that plays `actions` once per turn, then stops."""

    def __init__(self, actions: list[IAction] | None = None):
        self.actions = actions or []
        self.pending: list[IAction] = list(self.actions)
        self.ended: list[tuple[bool, int]] = []
        self.errors: list[IActionError] = []

    def game_ended(self, win: bool, level: int) -> None:
        self.ended.append((win, level))

    def selectReward(self) -> IAction:
        return NoAction()

    def selectAction(self) -> IAction | None:
        if self.pending:
            return self.pending.pop(0)
        self.pending = list(self.actions)  # ready for the next turn
        return None

    def selectDice(self) -> IAction:
        return NoAction()

    def rollDice(self) -> IAction:
        return NoAction()
    
    def action_error(self, error: IActionError) -> None:
        self.errors.append(error)


def make_manager(mocker: MockerFixture, grids: list[list[str]], gamer: FakeGamer, player_hp: int = 3, monster_attack: int = 5) -> GameManager:
    monster = make_monster(attack=monster_attack, range=2, hp=4)
    board = Board(
        grids=[make_grid(rows, monster) for rows in grids],
        players=[make_player(hp=player_hp)],
    )
    return GameManager(
        board=board,
        gamers=[gamer],
        loader_new_game=mocker.Mock(spec=BoardLoader),
        loader_maps=mocker.Mock(spec=GridLoader),
        saver=mocker.Mock(spec=BoardSaver),
        player_manager=PlayerManager(),
        monster_manager=MonsterManager(),
        grid_loader=mocker.Mock(spec=GridLoader),
    )


### small checks ###

def test_a_new_game_manager_starts_at_level_zero(mocker: MockerFixture):
    manager = make_manager(mocker, [SAFE_GRID], FakeGamer())

    assert manager.level == 0


def test_game_is_over_when_every_player_has_no_hp(mocker: MockerFixture):
    manager = make_manager(mocker, [SAFE_GRID], FakeGamer())
    assert manager._gameOver() is False  # type: ignore

    manager.board.players[0].hp = 0

    assert manager._gameOver() is True  # type: ignore


def test_level_is_ended_when_there_is_no_map(mocker: MockerFixture):
    manager = make_manager(mocker, [SAFE_GRID], FakeGamer())

    assert manager._endLevel() is True  # type: ignore


def test_level_is_ended_only_when_every_monster_has_no_hp(mocker: MockerFixture):
    manager = make_manager(mocker, [SAFE_GRID], FakeGamer())
    manager.board.createMap(0)
    assert manager._endLevel() is False  # type: ignore

    manager.board.current_map.monsters[0].hp = 0  # type: ignore

    assert manager._endLevel() is True  # type: ignore


def test_game_is_won_only_when_the_last_level_is_cleared(mocker: MockerFixture):
    manager = make_manager(mocker, [SAFE_GRID, SAFE_GRID], FakeGamer())
    manager.board.createMap(0)
    manager.level = 0
    manager.board.current_map.monsters[0].hp = 0  # type: ignore
    assert manager._gameWin() is False  # first level cleared, one left  # type: ignore

    manager.board.createMap(1)
    manager.level = 1
    assert manager._gameWin() is False  # last level, monster alive  # type: ignore

    manager.board.current_map.monsters[0].hp = 0  # type: ignore
    assert manager._gameWin() is True  # type: ignore


### the game loop ###

def test_start_game_is_lost_when_the_monster_kills_the_player(mocker: MockerFixture):
    gamer = FakeGamer()
    manager = make_manager(mocker, [LOSE_GRID], gamer, player_hp=3, monster_attack=5)

    manager.startGame()

    assert gamer.ended == [(False, 0)]
    assert manager.board.players == []


def test_start_game_removes_a_dead_player_from_the_map_too(mocker: MockerFixture):
    manager = make_manager(mocker, [LOSE_GRID], FakeGamer(), player_hp=3, monster_attack=5)

    manager.startGame()

    assert manager.board.current_map.players == []  # type: ignore


def test_start_game_plays_the_actions_chosen_by_the_gamer(mocker: MockerFixture):
    class Recorder(IAction):
        def __init__(self) -> None:
            self.maps: list[Map] = []

        def execute(self, map: Map) -> None:
            self.maps.append(map)

    recorder = Recorder()
    manager = make_manager(mocker, [LOSE_GRID], FakeGamer([recorder]))

    manager.startGame()

    assert recorder.maps == [manager.board.current_map]


def test_start_game_relays_action_errors_to_the_gamer(mocker: MockerFixture):
    error = TestActionError()
    gamer = FakeGamer([FailingAction(error)])
    manager = make_manager(mocker, [LOSE_GRID], gamer, player_hp=3, monster_attack=5)

    manager.startGame()

    assert gamer.errors == [error]


def test_start_game_is_won_when_the_last_level_is_cleared(mocker: MockerFixture):
    gamer = FakeGamer([KillMonsters()])
    manager = make_manager(mocker, [SAFE_GRID, SAFE_GRID], gamer)

    manager.startGame()

    assert gamer.ended == [(True, 1)]


def test_level_is_ended_when_a_monster_has_negative_hp(mocker: MockerFixture):
    manager = make_manager(mocker, [SAFE_GRID], FakeGamer())
    manager.board.createMap(0)
    manager.board.current_map.monsters[0].hp = -2  # type: ignore

    assert manager._endLevel() is True  # type: ignore


def test_game_is_over_when_a_player_has_negative_hp(mocker: MockerFixture):
    manager = make_manager(mocker, [SAFE_GRID], FakeGamer())
    manager.board.players[0].hp = -3

    assert manager._gameOver() is True  # type: ignore


def test_start_game_removes_every_player_that_dies_on_the_same_turn(mocker: MockerFixture):
    # each monster is next to a different player and kills it
    gamer = FakeGamer()
    manager = make_manager(mocker, [["PM.", "PM.", "..."]], gamer, monster_attack=5)
    manager.board = Board(
        grids=manager.board.grids,
        players=[make_player(hp=1), make_player(hp=1)],
    )

    manager.startGame()

    assert manager.board.players == []
    assert manager.board.current_map.players == []  # type: ignore
    assert gamer.ended == [(False, 0)]
