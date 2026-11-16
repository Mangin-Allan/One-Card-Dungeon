from pathlib import Path


from ocd_app.services.IGameManagerService import IGameManagerService
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.AbcState import AbcState


class LibGameManagerService(IGameManagerService):
    """
    This class is a concrete implementation of the AbcGameManagerService interface.
    It provides the necessary methods to manage the game state and actions.
    """

    def __init__(self, path: str, players : list[AbcPlayer] | None, game_id: str):
        """
        Start a new game, or open a saved one.

        Args:
            path (str): The map file of a new game, or the save file of a saved game.
            players (list[AbcPlayer] | None): The players of a new game, None to open a saved game.
            game_id (str): The identifier of the game, which names its save file.
        """
        self.manager = GameManager(path, players)
        self._game_id = game_id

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
        Save the current game to a file.

        Args:
            path (Path): The file to write.
        """
        self.manager.save(str(path))

    def game_id(self) -> str:
        """Return the identifier of the game, which names its save file."""
        return self._game_id
