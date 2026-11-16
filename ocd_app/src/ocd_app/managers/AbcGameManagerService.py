from abc import ABC, abstractmethod

from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.ILoader import ILoader
from ocd_lib.interfaces.ISaver import ISaver
from ocd_lib.loaders.BoardLoader import BoardLoader
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.AbcState import AbcState


class AbcGameManagerService(ABC):
    board: Board
    loader_new_game: ILoader[Board]
    loader_maps: ILoader[list[Grid]]
    saver: ISaver[Board]
    player_manager: PlayerManager
    monster_manager: MonsterManager
    state: AbcState


    def __init__(self, path: str, players : list[AbcPlayer] | None) -> None:
        """
        Create a game manager.

        Args:
            path (Path): The path to the game data.
            players (list[AbcPlayer]): The list of players in the game.
        """
        self.loader_new_game = BoardLoader()
        self.loader_maps = GridLoader()
        if players is not None:
            grid = self.loader_maps.load(path)
            self.board = Board(grid, players, 0)
        else:
            self.board = self.loader_new_game.load(path)
        self.player_manager = PlayerManager()
        self.monster_manager = MonsterManager()
        

    @abstractmethod
    def next(self) -> None:
        """Advance the game state to the next turn."""

    @abstractmethod
    def execute(self, action: IAction):
        """
        Execute an action in the current game state.

        Args:
            action (IAction): The action to be executed.
        """
