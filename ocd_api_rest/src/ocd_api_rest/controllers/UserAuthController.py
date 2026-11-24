"""FastAPI routes for player registration and login."""

from typing import ClassVar

from fastapi import APIRouter, HTTPException
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.dtos.RefreshDTOIn import RefreshDTOIn
from ocd_api_rest.dtos.TokenDTOOut import TokenDTOOut
from ocd_api_rest.dtos.UserAuthDTOIn import UserAuthDTOIn
from ocd_api_rest.services.UserAuthService import UserAuthService


class UserAuthController:
    """Exposes the ``/auth`` resources.

    Attributes:
        router (ClassVar[APIRouter]): FastAPI router containing auth routes.
        _service (ClassVar[UserAuthService | None]): Shared service instance;
            created on first use.
    """

    router: ClassVar[APIRouter] = APIRouter()
    _service: ClassVar[UserAuthService | None] = None

    @classmethod
    def _get_service(cls) -> UserAuthService:
        """Builds once the shared service used by the routes.

        Returns:
            UserAuthService: Shared auth service.
        """
        if cls._service is None:
            cls._service = UserAuthService()
        return cls._service

    @router.post("/register", status_code=201)
    @staticmethod
    async def register(data: UserAuthDTOIn) -> PlayerDTOOut:
        """POST ``/auth/register`` creates a player.

        Args:
            data (UserAuthDTOIn): Username and password of the new player.

        Returns:
            PlayerDTOOut: Created player with its identifier.

        Raises:
            HTTPException: 409 if the username is already taken.
        """
        try:
            return await UserAuthController._get_service().register(data)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @router.post("/token")
    @staticmethod
    async def getToken(data: UserAuthDTOIn) -> TokenDTOOut:
        """POST ``/auth/token`` exchanges credentials for an access token and a refresh token.

        Args:
            data (UserAuthDTOIn): Username and password of the player.

        Returns:
            TokenDTOOut: Short access token (Bearer) and long refresh token.

        Raises:
            HTTPException: 401 if the credentials are wrong.
        """
        tokens = await UserAuthController._get_service().getToken(data.username, data.password)
        if tokens is None:
            raise HTTPException(
                status_code=401,
                detail="Incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return tokens

    @router.post("/refresh")
    @staticmethod
    async def refresh(data: RefreshDTOIn) -> TokenDTOOut:
        """POST ``/auth/refresh`` exchanges a refresh token for new tokens.

        Called by the client when its access token has expired. The refresh token sent is
        used once: a new one is given with the new access token.

        Args:
            data (RefreshDTOIn): Refresh token of the session.

        Returns:
            TokenDTOOut: New access token and new refresh token.

        Raises:
            HTTPException: 401 if the refresh token is unknown, already used, or expired:
                the player has to log in again.
        """
        tokens = await UserAuthController._get_service().refresh(data.refresh_token)
        if tokens is None:
            raise HTTPException(
                status_code=401, detail="Session expired", headers={"WWW-Authenticate": "Bearer"}
            )
        return tokens

    @router.post("/logout", status_code=204)
    @staticmethod
    async def logout(data: RefreshDTOIn) -> None:
        """POST ``/auth/logout`` ends the session of a refresh token.

        Args:
            data (RefreshDTOIn): Refresh token of the session to end.
        """
        await UserAuthController._get_service().logout(data.refresh_token)
