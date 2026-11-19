from pydantic import BaseModel


class SaveDTOIn(BaseModel):
    name: str
    player1: int | None
    player2: int | None
    data: str