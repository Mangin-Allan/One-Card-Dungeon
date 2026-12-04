"""The game of the application, given by the GameManager of ocd_lib."""

from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.AbcState import AbcState


class LibGameManagerService(IGameManagerService):
    """
    The implementation of IGameManagerService on the GameManager of ocd_lib.

    The library only gives and takes the JSON of a game: the application decides
    where it is kept (the API, through ISaveService).

    Attributes:
        manager (GameManager): The game of the library.
        save_id (int | None): The save of this game in the API, None until it is saved.

    Methods:
        new_game(cls, map_path: str, players: list[AbcPlayer], game_id: str) -> LibGameManagerService:
            Start a new game.
        from_save(cls, save_json: str, game_id: str, save_id: int | None, crash_id: int | None) -> LibGameManagerService:
            Open a saved game.
        next(self) -> None:
            Advance the game state to the next turn.
        execute(self, action: IAction) -> None:
            Execute an action in the current game state.
        reverse(self, number: int = -1):
            Allow the user to reverse action that he have executed.
        board(self) -> Board:
            Return the current game board.
        state(self) -> AbcState:
            Return the current state of the game.
        serialise(self) -> str:
            Return the JSON of the current game.
        game_id(self) -> str:
            Return the identifier of the game.
    """

    def __init__(self, manager: GameManager, game_id: str, save_id: int | None = None):
        """
        Wrap a game. Use new_game or from_save to create one.

        Args:
            manager (GameManager): The game of the library.
            game_id (str): The identifier of the game, which names its save.
            save_id (int | None): The save of this game in the API, None if not saved yet.
        """
        self.manager = manager
        self._game_id = game_id
        self.save_id = save_id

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
    def from_save(
        cls, save_json: str, game_id: str, save_id: int | None, crash_id: int | None = None
    ) -> "LibGameManagerService":
        """
        Open a saved game: give its JSON to the library.

        Args:
            save_json (str): The JSON of the saved game.
            game_id (str): The identifier of the game, the name of the save.
            save_id (int | None): The save in the API, replaced when the game is saved again
                (None for the crash copy of a game never saved).
            crash_id (int | None): The crash copy the game was loaded from, which its autosave goes on writing.

        Returns:
            LibGameManagerService: The saved game, ready to be played again.

        Raises:
            ValueError: If the text is not valid JSON.
            TypeError: If the JSON is not a valid saved game.
        """
        game = cls(GameManager.from_save(save_json), game_id, save_id)
        game.crash_id = crash_id
        return game

    @property
    def turn_number(self) -> int:
        """Return the turn number tracked and serialized by the game library."""
        return self.manager.turn_number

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

    def can_reverse(self, player: int, number: int = -1) -> bool:
        return self.manager.can_reverse(player, number)

    def reverse(self, number: int = -1):
        self.manager.reverse(number)

    def board(self) -> Board:
        """Return the current game board."""
        return self.manager.board

    def state(self) -> AbcState:
        """Return the current state of the game."""
        return self.manager.state

    def serialise(self) -> str:
        """Return the JSON of the current game, given by the library."""
        return self.manager.serialise()

    def game_id(self) -> str:
        """Return the identifier of the game, which names its save."""
        return self._game_id
