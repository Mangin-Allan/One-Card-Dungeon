"""FastAPI routes for player registration and login."""

from typing import ClassVar

from fastapi import APIRouter, HTTPException
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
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
        """POST ``/auth/token`` exchanges credentials for an access token.

        Args:
            data (UserAuthDTOIn): Username and password of the player.

        Returns:
            TokenDTOOut: Bearer token whose subject is the player id.

        Raises:
            HTTPException: 401 if the credentials are wrong.
        """
        token = await UserAuthController._get_service().getToken(
            data.username, data.password
        )
        if token is None:
            raise HTTPException(
                status_code=401,
                detail="Incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return TokenDTOOut(access_token=token)
