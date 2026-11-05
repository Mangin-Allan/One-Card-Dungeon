import json
from pydantic import TypeAdapter
from interfaces.ISaver import ISaver
from models.board.Grid import Grid


class GridSaver(ISaver[list[Grid]]):
    def save(self, file_path: str, data: list[Grid]) -> None:
        json = self.serialise(data)
        
        with open(file_path, encoding="utf-8") as file:
            file.write(json)

    def serialise(self, data: list[Grid]) -> str:
        return json.dumps({"grids": TypeAdapter(list[Grid]).dump_python(data)})


