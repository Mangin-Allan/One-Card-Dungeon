import json
from ctypes import ArgumentError
from typing import cast

from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.ISaver import ISaver
from ocd_lib.loaders.BoardLoader import BoardLoader
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.savers.BoardSaver import BoardSaver
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateRollDice import StateRollDice


class GameManager:
    """
    The manager that runs the whole game.
    It links the board, the gamers and the entity managers together.

    It never reads nor writes a save file: a saved game goes in and out as a JSON text,
    the application decides where it is kept.

    Attributes:
        board (Board): The board that stores the whole game.
        saver (ISaver[Board]): The saver used to turn the current game into JSON.
        player_manager (PlayerManager): The manager that handles the actions of the players.
        monster_manager (MonsterManager): The manager that handles the actions of the monsters.
        state (AbcState): The current state of the game.
        turn_number (int): The current turn, starting at 1 and stored in saved games.

    Methods:
        new_game(cls, map_path: str, players: list[AbcPlayer]) -> GameManager:
            Start a new game on the maps of a file.
        from_save(cls, save_json: str) -> GameManager:
            Resume a saved game from its JSON.
        serialise(self) -> str:
            Turn the game into JSON, to be resumed later with from_save.
        next(self) -> None:
            Switch to the next state of the game.
        execute(self, action: IAction) -> None:
            Check if an action is executable in the current state and execute it.
        reverse(self, number: int = -1) -> None:
            Allow the user to reverse action that he have executed.
    """

    board: Board
    saver: ISaver[Board]
    player_manager: PlayerManager
    monster_manager: MonsterManager
    state: AbcState
    turn_number: int

    def __init__(self, board: Board) -> None:
        """
        Create a game manager on a board. Use new_game or from_save to build the board.

        Args:
            board (Board): The board of the game. Its current map is created if it has none.
        """
        self.board = board
        self.saver = BoardSaver()
        self.player_manager = PlayerManager()
        self.monster_manager = MonsterManager()
        self.turn_number = 1
        if self.board.current_map is None:
            self.board.createMap(self.board.current_map_index or 0)
        self.state: AbcState = StateRollDice(self.board)

    @classmethod
    def new_game(cls, map_path: str, players: list[AbcPlayer]) -> "GameManager":
        """
        Start a new game on the first level of a maps file.

        Args:
            map_path (str): The JSON file of the maps (a difficulty level).
            players (list[AbcPlayer]): The players of the game.

        Returns:
            GameManager: The manager of the new game.
        """
        grids = GridLoader().load(map_path)
        return cls(Board(grids, players, 0))

    @classmethod
    def from_save(cls, save_json: str) -> "GameManager":
        """
        Resume a saved game from its JSON, as given by serialise.

        Args:
            save_json (str): The JSON of the saved game.

        Returns:
            GameManager: The manager of the saved game, on the level and the map it was saved.

        Raises:
            ValueError: If the text is not valid JSON.
            TypeError: If the JSON is not a valid saved game.
        """
        raw_data: object = json.loads(save_json)
        if not isinstance(raw_data, dict):
            raise TypeError("The JSON file must contain a game object.")

        data = cast(dict[str, object], raw_data)
        turn_number = data.get("turn_number", 1)
        if not isinstance(turn_number, int) or isinstance(turn_number, bool) or turn_number < 1:
            raise TypeError("The 'turn_number' field must be a positive integer.")

        game = cls(BoardLoader().load_json(save_json))
        game.turn_number = turn_number
        return game

    def copy_for_simulation(self) -> "GameManager":
        """
        Copy the game to play moves in advance (the bot): copied board and state, shared
        managers. Nothing done on the copy changes this game, nor redraws the screen.

        Returns:
            GameManager: The copy of the game.
        """
        clone = GameManager.__new__(GameManager)
        clone.board = self.board.copy_for_simulation()
        clone.saver = self.saver
        clone.player_manager = self.player_manager
        clone.monster_manager = self.monster_manager
        clone.state = self.state.copy_for_simulation()
        clone.turn_number = self.turn_number
        return clone

    def serialise(self) -> str:
        """
        Turn the game into JSON, to be resumed later with from_save.

        Returns:
            str: The JSON of the game. Where to keep it is up to the application.
        """
        raw_save_data: object = json.loads(self.saver.serialise(self.board))
        if not isinstance(raw_save_data, dict):
            raise TypeError("The game saver must return a JSON object.")
        save_data = cast(dict[str, object], raw_save_data)
        save_data["turn_number"] = self.turn_number
        return json.dumps(save_data)


    def next(self):
        """
        Switch to the next state of the game.

        It can raise an error when the current state dosn't allow change,
        or if there's an error in the new state initialisation.

        The board turn number advances after a player phase, and when a new level starts.
        """
        previous_state = self.state
        next_state = self.state.next(self.board)

        self.state = next_state(self.board)
        if isinstance(self.state, StateMonster) or (
            isinstance(self.state, StateRollDice) and isinstance(previous_state, StateEndLvl)
        ):
            self.board.advance_turn()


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

    def can_reverse(self, player: int, number: int = -1) -> bool:
        """
        Tell if the action(s) can be reversed.

        Args:
            player: The player that is willing to undo the action
            number: The number of action, if -1 it will reverse all actions. default : -1
        
        Returns:
            bool: If it can be reversed.
        """
        return self.state.can_reverse(player, number) 

    def reverse(self, number: int = -1):
        """
        Allow the user to reverse action that he have executed.
        It will reverse from the last one to the old one.

        Args:
            number: The number of action, if -1 it will reverse all actions. default : -1
        """
        self.state.reverse(self.board, number)