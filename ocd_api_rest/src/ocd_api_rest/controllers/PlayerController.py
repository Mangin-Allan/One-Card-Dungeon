"""FastAPI routes to find players."""

from typing import ClassVar

from fastapi import APIRouter, HTTPException
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.services.UserAuthService import UserAuthService
from ocd_api_rest.shared.CurrentPlayer import CurrentPlayer


class PlayerController:
    """Exposes the ``/players`` resources; they need a token.

    Attributes:
        router (ClassVar[APIRouter]): FastAPI router containing player routes.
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

    @router.get("/")
    @staticmethod
    async def get_by_username(username: str, player_id: CurrentPlayer) -> PlayerDTOOut:
        """GET ``/players/?username=<pseudo>`` finds a player, e.g. the partner of a save.

        Args:
            username (str): Unique player name.
            player_id (int): Identifier of the authenticated player (unused,
                the route only needs a valid token).

        Returns:
            PlayerDTOOut: The id and the username of the player.

        Raises:
            HTTPException: 404 if no account has this name.
        """
        del player_id
        player = await PlayerController._get_service().get_by_username(username)
        if player is None:
            raise HTTPException(status_code=404, detail="Player not found")
        return player
