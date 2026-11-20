"""FastAPI dependency giving the id of the player who sends the request."""

from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ocd_api_rest.shared.AuthManager import AuthManager

_bearer = HTTPBearer(auto_error=False)


def current_player_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> int:
    """Reads the ``Authorization: Bearer <token>`` header.

    Args:
        credentials (HTTPAuthorizationCredentials | None): Header parsed by
            FastAPI, or ``None`` when it is absent.

    Returns:
        int: Identifier of the player stored in the token.

    Raises:
        HTTPException: 401 if the token is absent, invalid or expired.
    """
    if credentials is not None:
        try:
            return int(AuthManager.getInstance().decode_token(credentials.credentials))
        except ValueError:
            pass
    raise HTTPException(
        status_code=401,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


CurrentPlayer = Annotated[int, Depends(current_player_id)]
"""Type of a route parameter receiving the id of the authenticated player."""
