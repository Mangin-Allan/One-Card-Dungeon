import json
from typing import Any

from interfaces.ILoader import ILoader
from models.board.Grid import Grid
from models.board.Tile import Tile
from models.entities.Monster import Monster


class GridLoader(ILoader[list[Grid]]):
    """
    A class to load a grid from a file.
    """

    def load(self, file_path: str) -> list[Grid]:
        """
        Load grids from a JSON file.

        Args:
            file_path (str): The path to the file to load.
        """
        with open(file_path, encoding="utf-8") as file:
            data: Any = json.load(file)

        grid_data = data.get("grids") if isinstance(data, dict) else None
        if not isinstance(grid_data, list):
            raise TypeError("The JSON file must contain a 'grids' list.")

        grids: list[Grid] = []
        for item in grid_data:
            if not isinstance(item, dict):
                raise TypeError("Each grid must be represented by a JSON object.")

            tiles_data = item.get("tiles")
            monster_data = item.get("monster")
            if not isinstance(tiles_data, list) or not isinstance(monster_data, dict):
                raise TypeError("Each grid must contain 'tiles' and 'monster'.")

            tiles = [
                [
                    Tile(
                        walkable=tile["walkable"],
                        spawnMonster=tile["spawnMonster"],
                        spawnPlayer=tile["spawnPlayer"],
                    )
                    for tile in row
                ]
                for row in tiles_data
            ]
            monster = Monster(
                pv=monster_data["pv"],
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

### ZONE DE TESTS ###

def display_grid(grid: Grid) -> str:
    """Return a text representation of a grid."""
    rows = []
    for row in grid.tiles:
        cells = []
        for tile in row:
            if tile.spawnPlayer:
                cells.append("@")
            elif tile.spawnMonster:
                cells.append("&")
            elif tile.walkable:
                cells.append(" ")
            else:
                cells.append("+")
        rows.append("".join(cells))
    return "\n".join(rows)

if __name__ == "__main__":
    loader = GridLoader()
    grids = loader.load("var/test.json")
    for grid in grids:
        print(display_grid(grid) + '\n')
        print('\n')