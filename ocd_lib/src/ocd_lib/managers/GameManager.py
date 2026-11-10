from ctypes import ArgumentError

from ocd_lib.interfaces.ILoader import ILoader
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.ISaver import ISaver
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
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
        startGame(self) -> None:
            Start the game on the first level.
        _gameOver(self) -> None:
            End the game when the players lose.
        _endLevel(self) -> None:
            End the current level when the players win.
    """

    def __init__(
        self,
        board: Board,
        loader_new_game: ILoader[Board],
        loader_maps: ILoader[list[Grid]],
        saver: ISaver[Board],
        player_manager: PlayerManager,
        monster_manager: MonsterManager,
        grid_loader: GridLoader,
    ):
        """
        Create a game manager.

        Args:
            board (Board): The board that stores the whole game.
            loader (ILoader): The loader used to load a saved game.
            saver (ISaver): The saver used to save the current game.
            player_manager (PlayerManager): The manager that handles the actions of the players.
            monster_manager (MonsterManager): The manager that handles the actions of the monsters.
            grid_loader (GridLoader): The loader used to load the grids of the game.
        """
        self.board = board
        self.loader_new_game = loader_new_game
        self.loader_maps = loader_maps
        self.saver = saver
        self.player_manager = player_manager
        self.monster_manager = monster_manager
        self.grid_loader = grid_loader

        
        self.state: AbcState = StateRollDice(self.board)
    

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