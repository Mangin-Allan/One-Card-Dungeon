import json
from typing import Any, cast

from ocd_lib.interfaces.ILoader import ILoader
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster


class GridLoader(ILoader[list[Grid]]):
    """
    A class to load a list of grid from a file.
    """

    def load(self, file_path: str) -> list[Grid]:
        """
        Load grids from a JSON file.

        Args:
            file_path (str): The path to the file to load.
        """
        with open(file_path, encoding="utf-8") as file:
            data: object = json.load(file)

        return self.load_data(data)

    def load_data(self, data: object) -> list[Grid]:
        """Load grids from an already decoded JSON object."""
        # TODO: validate every level (value types, rows of equal length, a monster tile, a player
        # spawn, a known monster name): some broken maps are accepted here and crash during the game.
        if not isinstance(data, dict):
            raise TypeError("The JSON file must contain a board object.")
        data = cast(dict[str, Any], data)
        grid_data = data.get("grids")
        if not isinstance(grid_data, list):
            raise TypeError("The JSON file must contain a 'grids' list.")
        grid_data = cast(list[object], grid_data)

        grids: list[Grid] = []
        for item in grid_data:
            if not isinstance(item, dict):
                raise TypeError("Each grid must be represented by a JSON object.")
            item = cast(dict[str, Any], item)

            tiles_data = item.get("tiles")
            monster_data = item.get("monster")
            if not isinstance(tiles_data, list) or not isinstance(monster_data, dict):
                raise TypeError("Each grid must contain 'tiles' and 'monster'.")
            tiles_data = cast(list[object], tiles_data)
            monster_data = cast(dict[str, Any], monster_data)

            tiles: list[list[Tile]] = []
            for row in tiles_data:
                if not isinstance(row, list):
                    raise TypeError("Each grid row must be represented by a JSON list.")
                row = cast(list[object], row)

                tile_row: list[Tile] = []
                for tile in row:
                    if not isinstance(tile, dict):
                        raise TypeError("Each tile must be represented by a JSON object.")
                    tile = cast(dict[str, Any], tile)
                    tile_row.append(
                        Tile(
                            walkable=tile["walkable"],
                            spawn_monster=tile["spawn_monster"],
                            spawn_player=tile["spawn_player"],
                        )
                    )
                tiles.append(tile_row)

            monster = Monster(
                hp=monster_data["hp"],
                move=monster_data["move"],
                attack=monster_data["attack"],
                defense=monster_data["defense"],
                range=monster_data["range"],
                posx=monster_data["posx"],
                posy=monster_data["posy"],
                name=monster_data["name"],
            )
            grids.append(Grid(tiles=tiles, monster=monster))

        return grids