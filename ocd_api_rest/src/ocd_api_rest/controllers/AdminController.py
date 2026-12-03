"""FastAPI routes for administrator-only player management."""

from typing import ClassVar

from fastapi import APIRouter, HTTPException, Response
from ocd_api_rest.dtos.AdminPasswordDTOIn import AdminPasswordDTOIn
from ocd_api_rest.dtos.AdminPlayerDTOOut import AdminPlayerDTOOut
from ocd_api_rest.dtos.AdminRoleDTOIn import AdminRoleDTOIn
from ocd_api_rest.services.UserAuthService import (
    PlayerAdminActionError,
    PlayerNotFoundError,
    UserAuthService,
)
from ocd_api_rest.shared.CurrentPlayer import CurrentAdmin


class AdminController:
    """Exposes account management routes, all requiring a persisted admin role."""

    router: ClassVar[APIRouter] = APIRouter()
    _service: ClassVar[UserAuthService | None] = None

    @classmethod
    def _get_service(cls) -> UserAuthService:
        if cls._service is None:
            cls._service = UserAuthService()
        return cls._service

    @router.get("/users")
    @staticmethod
    async def get_users(_: CurrentAdmin) -> list[AdminPlayerDTOOut]:
        """Returns all accounts without password or token data."""
        return await AdminController._get_service().get_admin_players()

    @router.put("/users/{player_id}/password", status_code=204)
    @staticmethod
    async def set_password(
        player_id: int, data: AdminPasswordDTOIn, _: CurrentAdmin
    ) -> Response:
        """Sets a new password and revokes the target's refresh sessions."""
        try:
            await AdminController._get_service().change_password(player_id, data.password)
        except PlayerNotFoundError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        return Response(status_code=204)

    @router.put("/users/{player_id}/role", status_code=204)
    @staticmethod
    async def set_role(
        player_id: int, data: AdminRoleDTOIn, admin_id: CurrentAdmin
    ) -> Response:
        """Promotes or demotes another account."""
        try:
            await AdminController._get_service().set_admin_role(
                player_id, data.is_admin, admin_id
            )
        except PlayerNotFoundError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except PlayerAdminActionError as error:
            raise HTTPException(status_code=403, detail=str(error)) from error
        return Response(status_code=204)

    @router.delete("/users/{player_id}", status_code=204)
    @staticmethod
    async def delete_user(player_id: int, admin_id: CurrentAdmin) -> Response:
        """Deletes an account and every save associated with it, including shared saves."""
        try:
            await AdminController._get_service().delete_player(player_id, admin_id)
        except PlayerNotFoundError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except PlayerAdminActionError as error:
            raise HTTPException(status_code=403, detail=str(error)) from error
        return Response(status_code=204)
