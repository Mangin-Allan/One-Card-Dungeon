from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.models.entities.playerType.Player_base import PlayerBase
from ocd_lib.savers.BoardSaver import BoardSaver
from ocd_lib.state.StateRollDice import StateRollDice
from utils.ascii_map import make_grid


def new_player(hp: int = 10, move: int = 1, attack: int = 1, defense: int = 1, range: int = 2) -> PlayerBase:
    """A fresh player: no dice yet, totals equal to the base stats."""
    return PlayerBase(hp, 10, move, attack, defense, range, 0, 0, move, attack, defense)


def new_game(levels: list[list[str]], monster: Monster, player: AbcPlayer, *others: AbcPlayer) -> GameManager:
    """A game on the first level, one grid (ascii drawing) per level. The players take the 'P' tiles in reading order."""
    board = Board(grids=[make_grid(rows, monster) for rows in levels], players=[player, *others])
    board.createMap(0)
    game = GameManager.__new__(GameManager)
    game.board = board
    game.saver = BoardSaver()
    game.player_manager = PlayerManager()
    game.monster_manager = MonsterManager()
    game.state = StateRollDice(game.board)
    return game


def map_of(game: GameManager) -> Map:
    assert game.board.current_map is not None
    return game.board.current_map


def roll_and_assign(game: GameManager, dice: tuple[int, int, int], assign: tuple[int, int, int] = (0, 1, 2)) -> None:
    """From the RollDice state to the Player state: roll `dice`, assign them (move, attack, defense)."""
    game.execute(DefinedRollDiceAction(0, [dice]))
    game.next()
    game.execute(AssignDiceAction(0, *assign))
    game.next()
