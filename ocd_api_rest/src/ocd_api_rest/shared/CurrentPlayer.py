"""FastAPI dependency giving the id of the player who sends the request."""

from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ocd_api_rest.repositorys.UserAuthRepository import UserAuthRepository
from ocd_api_rest.shared.AuthManager import AuthManager

_bearer = HTTPBearer(auto_error=False)


async def current_player_id(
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
            player_id = int(AuthManager.getInstance().decode_token(credentials.credentials))
        except ValueError:
            pass
        else:
            player = await UserAuthRepository().get(player_id)
            if player is not None:
                return player_id
    raise HTTPException(
        status_code=401,
        detail="Not authenticated or account no longer exists",
        headers={"WWW-Authenticate": "Bearer"},
    )


CurrentPlayer = Annotated[int, Depends(current_player_id)]
"""Type of a route parameter receiving the id of the authenticated player."""


async def current_admin_id(player_id: CurrentPlayer) -> int:
    """Requires the authenticated player to have administrator privileges."""
    player = await UserAuthRepository().get(player_id)
    if player is None or not player.is_admin:
        raise HTTPException(status_code=403, detail="Administrator access required")
    return player_id


CurrentAdmin = Annotated[int, Depends(current_admin_id)]
"""Type of a route parameter receiving the id of an authenticated administrator."""
