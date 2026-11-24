"""Input DTO used to renew the tokens or to log out."""

from pydantic import BaseModel, Field


class RefreshDTOIn(BaseModel):
    """Refresh token sent by the client.

    Attributes:
        refresh_token (str): Refresh token given at the login or at the last renewal.
    """

    refresh_token: str = Field(min_length=1)
