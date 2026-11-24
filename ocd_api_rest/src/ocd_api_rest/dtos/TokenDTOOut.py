"""Output DTO returned after a successful login."""

from pydantic import BaseModel


class TokenDTOOut(BaseModel):
    """Access token to send in the ``Authorization: Bearer`` header.

    Attributes:
        access_token (str): Encoded JWT.
        expires_in (int): Seconds before the token expires, to renew it in time.
        token_type (str): Always ``"bearer"``.
    """

    access_token: str
    expires_in: int
    token_type: str = "bearer"
