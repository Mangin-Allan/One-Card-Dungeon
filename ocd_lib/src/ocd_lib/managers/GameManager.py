from ctypes import ArgumentError

from ocd_app.managers.AbcGameManagerService import AbcGameManagerService
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateRollDice import StateRollDice


class GameManager(AbcGameManagerService):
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

    def __init__(self, path: str, players: list[AbcPlayer] | None) -> None:
        """
        Create a game manager.

        Args:
            path: The path to the game data.
            players: The players for a new game, or None when loading a saved game.
        """
        super().__init__(path, players)
        self.board.createMap(0)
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