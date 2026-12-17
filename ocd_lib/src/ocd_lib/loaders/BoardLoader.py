import json
from typing import Any, cast

from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.interfaces.ILoader import ILoader
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.models.board.Board import Board
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from pydantic import PrivateAttr


class BoardLoader(ILoader[Board]):
    """ A class to load a board from a file.
    """

    _grid_loader: GridLoader = PrivateAttr()

    def __init__(self):
        super().__init__()
        self._grid_loader = GridLoader()

    def load(self, file_path: str) -> Board:
        """ Load a board from a JSON file.

        Args:
            file_path (str): The path to the file to load.
        """
        with open(file_path, encoding="utf-8") as file:
            return self.load_json(file.read())

    def load_json(self, json_text: str) -> Board:
        """ Load a board from a JSON text, for example a saved game read by the app.

        Args:
            json_text (str): The JSON of the board.

        Returns:
            Board: The board, with its current map resumed if the JSON is a saved game.

        Raises:
            ValueError: If the text is not valid JSON.
            TypeError: If the JSON is not a valid board.
        """
        raw_data: object = json.loads(json_text)

        if not isinstance(raw_data, dict):
            raise TypeError("The JSON file must contain a board object.")

        data = cast(dict[str, Any], raw_data)
        grids = self._grid_loader.load_data(data)
        player_data = data.get("players")
        if not isinstance(player_data, list):
            raise TypeError("The JSON file must contain a 'players' list.")
        player_data = cast(list[object], player_data)

        players = [self._load_player(item) for item in player_data]
        current_map_index = data.get("current_map_index")
        if current_map_index is not None and (
            not isinstance(current_map_index, int) or isinstance(current_map_index, bool)
        ):
            raise TypeError("The 'currentMapIndex' field must be an integer or null.")
        turn_number = data.get("turn_number", 1)
        if not isinstance(turn_number, int) or isinstance(turn_number, bool) or turn_number < 1:
            raise TypeError("The 'turn_number' field must be a positive integer.")

        board = Board(
            grids=grids,
            players=players,
            current_map_index=current_map_index,
            turn_number=turn_number,
        )
        # A saved game also stores the monsters still alive on the current map.
        # Without them, the board is a new game: its map is created later.
        monster_data = data.get("monsters")
        if monster_data is not None:
            if not isinstance(monster_data, list):
                raise TypeError("The 'monsters' field must be a list.")
            monster_data = cast(list[object], monster_data)

            monsters: list[tuple[int, int, int]] = []
            for item in monster_data:
                monster = self._load_monster(item)
                monsters.append(monster)

            level = 0
            if current_map_index is not None:
                level = current_map_index
            board.resumeMap(level, monsters)

        return board

    @staticmethod
    def _load_monster(data: object) -> tuple[int, int, int]:
        """ Load the state of a saved monster.

        Args:
            data (object): The JSON object of the monster.

        Returns:
            tuple[int, int, int]: The (posx, posy, hp) of the monster.

        Raises:
            TypeError: If the monster is not an object, or if one of its fields is not an integer.
        """
        if not isinstance(data, dict):
            raise TypeError("Each monster must be an object.")
        monster = cast(dict[str, object], data)

        posx = BoardLoader._load_monster_integer(monster, "posx")
        posy = BoardLoader._load_monster_integer(monster, "posy")
        hp = BoardLoader._load_monster_integer(monster, "hp")
        return (posx, posy, hp)

    @staticmethod
    def _load_monster_integer(data: dict[str, object], key: str) -> int:
        """ Load an integer field of a saved monster.

        Args:
            data (dict[str, object]): The JSON object of the monster.
            key (str): The name of the field.

        Returns:
            int: The value of the field.

        Raises:
            TypeError: If the field is missing or is not an integer (a boolean is refused).
        """
        value = data.get(key)
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"The '{key}' field of a monster must be an integer.")
        return value

    @staticmethod
    def _load_player(data: Any) -> AbcPlayer:
        return PlayerFactory.create(data)