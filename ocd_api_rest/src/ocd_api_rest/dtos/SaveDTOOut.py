from pydantic import BaseModel


class SaveDTOOut(BaseModel):
    id: int
    name: str
    player1: int | None
    player2: int | None
    data: str | None