from pydantic import BaseModel


class FileEntity(BaseModel):
    path: str
    data: str