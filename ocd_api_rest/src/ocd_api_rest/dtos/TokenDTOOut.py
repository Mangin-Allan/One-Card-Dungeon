"""Output DTO returned after a successful login."""

from pydantic import BaseModel


class TokenDTOOut(BaseModel):
    """Access token to send in the ``Authorization: Bearer`` header.

    Attributes:
        access_token (str): Encoded JWT.
        token_type (str): Always ``"bearer"``.
    """

    access_token: str
    token_type: str = "bearer"
