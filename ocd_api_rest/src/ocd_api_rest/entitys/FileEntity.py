"""Entity representing a save file in object storage."""

from pydantic import BaseModel


class FileEntity(BaseModel):
    """S3 path and textual content of a save.

    Attributes:
        path (str): Relative path or S3 key used for the object.
        data (str): Text content encoded as UTF-8 during the S3 write.
    """

    path: str
    data: str