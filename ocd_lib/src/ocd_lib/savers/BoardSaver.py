import json

from ocd_lib.interfaces.ISaver import ISaver
from ocd_lib.models.board.Board import Board
from ocd_lib.savers.GridSaver import GridSaver


class BoardSaver(ISaver[Board]):
    """
    Save a board to a JSON file.

    The tiles of the current map are not saved: they come from the grid of the level.
    Only what moves on it is saved: the players (with their position) and the monsters
    (their position and their health points).
    """

    _grid_saver: GridSaver

    def __init__(self) -> None:
        super().__init__()
        self._grid_saver = GridSaver()

    def save(self, file_path: str, data: Board) -> None:
        json_data = self.serialise(data)

        with open(file_path, "w", encoding="utf-8") as file:
            file.write(json_data)

    def serialise(self, data: Board) -> str:
        saved = data.model_dump(mode="json", exclude={"current_map": True})
        if data.current_map is not None:
            saved["monsters"] = [
                {"posx": monster.posx, "posy": monster.posy, "hp": monster.hp}
                for monster in data.current_map.monsters
            ]
        return json.dumps(saved)
