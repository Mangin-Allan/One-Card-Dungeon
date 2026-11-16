from ctypes import ArgumentError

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
from ocd_lib.savers.BoardSaver import BoardSaver
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateRollDice import StateRollDice


class GameManager:
    """
    The manager that runs the whole game.
    It links the board, the gamers and the entity managers together.

    Attributes:
        board (Board): The board that stores the whole game.
        loader (ILoader): The loader used to load a saved game.
        saver (ISaver): The saver used to save the current game.
        player_manager (PlayerManager): The manager that handles the actions of the players.
        monster_manager (MonsterManager): The manager that handles the actions of the monsters.
        grid_loader (GridLoader): The loader used to load the grids of the game.
        level (int): The index of the level currently played.

    Methods:
        save(self, path: str) -> None:
            Save the board to a file, to be loaded back later.
        startGame(self) -> None:
            Start the game on the first level.
        _gameOver(self) -> None:
            End the game when the players lose.
        _endLevel(self) -> None:
            End the current level when the players win.
    """

    board: Board
    loader_new_game: ILoader[Board]
    loader_maps: ILoader[list[Grid]]
    saver: ISaver[Board]
    player_manager: PlayerManager
    monster_manager: MonsterManager
    state: AbcState

    def __init__(self, path: str, players: list[AbcPlayer] | None) -> None:
        """
        Create a game manager.

        Args:
            path: The path to the game data.
            players: The players for a new game, or None when loading a saved game.
        """
        self.loader_new_game = BoardLoader()
        self.loader_maps = GridLoader()
        self.saver = BoardSaver()
        if players is not None:
            grid = self.loader_maps.load(path)
            self.board = Board(grid, players, 0)
        else:
            self.board = self.loader_new_game.load(path)
        self.player_manager = PlayerManager()
        self.monster_manager = MonsterManager()
        if self.board.current_map is None:
            self.board.createMap(self.board.current_map_index or 0)
        self.state: AbcState = StateRollDice(self.board)
    

    def save(self, path: str) -> None:
        """
        Save the board to a file, to be loaded back later.

        Args:
            path: The path of the file to write.
        """
        self.saver.save(path, self.board)


    def next(self):
        """
        Switch to the next state of the game.

        It can raise an error when the current state dosn't allow change,
        or if there's an error in the new state initialisation.
        """
        next_state = self.state.next(self.board)

        self.state = next_state(self.board)


    def execute(self, action: IAction):
        """
        Check if an action is executable in the current state and execute it.

        Raises:
            ArgumentError: If the action can't be executed in the state.
            RuntimeError: An unexpected error occure (the board is not fully initialized).
            IActionError: An error raised whenever there's an error in the action execution.
        """
        if not self.state.isValidAction(action):
            raise ArgumentError("Can't execute this action right now")
        
        if self.board.current_map is None:
            raise RuntimeError("An error happened while trying to execute an action : the board dosn't have a current map")

        action.execute(self.board.current_map)
        self.state.after_action_execution(self.board,action)