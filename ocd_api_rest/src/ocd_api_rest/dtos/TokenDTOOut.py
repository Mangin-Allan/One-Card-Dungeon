"""Output DTO returned after a successful login or renewal."""

from pydantic import BaseModel


class TokenDTOOut(BaseModel):
    """Tokens of a logged player.

    Attributes:
        access_token (str): Short JWT to send in the ``Authorization: Bearer`` header.
        refresh_token (str): Long token, only sent to ``/auth/refresh`` to get new tokens
            when the access token has expired, or to ``/auth/logout``.
        expires_in (int): Seconds before the access token expires.
        is_admin (bool): Whether this account has administrator privileges.
        token_type (str): Always ``"bearer"``.
    """

    access_token: str
    refresh_token: str
    expires_in: int
    is_admin: bool = False
    token_type: str = "bearer"
