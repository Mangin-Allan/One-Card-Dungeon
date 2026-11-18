"""The game of the application, given by the GameManager of ocd_lib."""

from pathlib import Path

from ocd_app.services.IGameManagerService import IGameManagerService
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.AbcState import AbcState


class LibGameManagerService(IGameManagerService):
    """
    The implementation of IGameManagerService on the GameManager of ocd_lib.

    It is also where the save files are read and written: the library only gives
    and takes the JSON of a game, the application decides where it is kept.

    Attributes:
        manager (GameManager): The game of the library.

    Methods:
        new_game(cls, map_path: str, players: list[AbcPlayer], game_id: str) -> LibGameManagerService:
            Start a new game.
        open_save(cls, path: Path) -> LibGameManagerService:
            Open a saved game.
        next(self) -> None:
            Advance the game state to the next turn.
        execute(self, action: IAction) -> None:
            Execute an action in the current game state.
        board(self) -> Board:
            Return the current game board.
        state(self) -> AbcState:
            Return the current state of the game.
        save(self, path: Path) -> None:
            Save the current game to a file.
        game_id(self) -> str:
            Return the identifier of the game.
    """

    def __init__(self, manager: GameManager, game_id: str):
        """
        Wrap a game. Use new_game or open_save to create one.

        Args:
            manager (GameManager): The game of the library.
            game_id (str): The identifier of the game, which names its save file.
        """
        self.manager = manager
        self._game_id = game_id

    @classmethod
    def new_game(cls, map_path: str, players: list[AbcPlayer], game_id: str) -> "LibGameManagerService":
        """
        Start a new game.

        Args:
            map_path (str): The JSON file of the maps (a difficulty level).
            players (list[AbcPlayer]): The players of the game.
            game_id (str): The identifier of the game, which names its save file.

        Returns:
            LibGameManagerService: The new game.
        """
        return cls(GameManager.new_game(map_path, players), game_id)

    @classmethod
    def open_save(cls, path: Path) -> "LibGameManagerService":
        """
        Open a saved game: read its file, then give its JSON to the library.

        Args:
            path (Path): The save file. Its name (without .json) is the identifier of the game.

        Returns:
            LibGameManagerService: The saved game, ready to be played again.

        Raises:
            OSError: If the file can't be read.
            ValueError: If the file is not valid JSON.
            TypeError: If the JSON is not a valid saved game.
        """
        save_json = path.read_text(encoding="utf-8")
        return cls(GameManager.from_save(save_json), path.stem)

    def next(self) -> None:
        """Advance the game state to the next turn."""
        self.manager.next()

    def execute(self, action: IAction):
        """
        Execute an action in the current game state.

        Args:
            action (IAction): The action to be executed.
        """
        self.manager.execute(action)


    def board(self) -> Board:
        """Return the current game board."""
        return self.manager.board

    def state(self) -> AbcState:
        """Return the current state of the game."""
        return self.manager.state

    def save(self, path: Path) -> None:
        """
        Save the current game to a file: the library gives its JSON, the file is written here.
        A file already there (the previous save of the same game) is replaced.

        Args:
            path (Path): The file to write.
        """
        path.write_text(self.manager.serialise(), encoding="utf-8")

    def game_id(self) -> str:
        """Return the identifier of the game, which names its save file."""
        return self._game_id
