from ocd_lib.interfaces.ISaver import ISaver
from ocd_lib.models.board.Board import Board
from ocd_lib.savers.GridSaver import GridSaver


class BoardSaver(ISaver[Board]):
    _grid_saver: GridSaver

    def __init__(self) -> None:
        super().__init__()
        self._grid_saver = GridSaver()

    def save(self, file_path: str, data: Board) -> None:
        json = self.serialise(data)

        with open(file_path, "w", encoding="utf-8") as file:
            file.write(json)

    def serialise(self, data: Board) -> str:
        return data.model_dump_json(exclude={"current_map": True})