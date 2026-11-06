from interfaces.IGamer import IGamer
from interfaces.ILoader import ILoader
from interfaces.ISaver import ISaver
from loaders.GridLoader import GridLoader
from managers.MonsterManager import MonsterManager
from managers.PlayerManager import PlayerManager
from models.board.Board import Board
from models.board.Grid import Grid


class GameManager:
    """
    The manager that runs the whole game.
    It links the board, the gamers and the entity managers together.

    Attributes:
        board (Board): The board that stores the whole game.
        gamers (list[IGamer]): The gamers that choose the actions to play.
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
        gamers: list[IGamer],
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
            gamers (list[IGamer]): The gamers that choose the actions to play.
            loader (ILoader): The loader used to load a saved game.
            saver (ISaver): The saver used to save the current game.
            player_manager (PlayerManager): The manager that handles the actions of the players.
            monster_manager (MonsterManager): The manager that handles the actions of the monsters.
            grid_loader (GridLoader): The loader used to load the grids of the game.
        """
        self.board = board
        self.gamers = gamers
        self.loader_new_game = loader_new_game
        self.loader_maps = loader_maps
        self.saver = saver
        self.player_manager = player_manager
        self.monster_manager = monster_manager
        self.grid_loader = grid_loader

        self.level = 0

    def startGame(self) -> None:
        """
        Start the game on the first level.
        """
        self.level = 0
        self.board.createMap(self.level)
        # TODO: game loop (gamers' turns, then monsters' turn)

    def _gameOver(self) -> None:
        """
        End the game when the players lose.
        """
        # TODO

    def _endLevel(self) -> None:
        """
        End the current level when the players win.
        """
        # TODO
