import json
from typing import Any, cast

from pydantic import PrivateAttr

from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.interfaces.ILoader import ILoader
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.models.board.Board import Board
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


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
            raw_data: object = json.load(file)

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

        return Board(
            grids=grids,
            players=players,
            current_map_index=current_map_index,
        )

    @staticmethod
    def _load_player(data: Any) -> AbcPlayer:
        return PlayerFactory.create(data)