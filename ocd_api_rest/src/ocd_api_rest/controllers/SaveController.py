"""FastAPI routes for managing saves."""

from typing import ClassVar, TypeVar

from fastapi import APIRouter, HTTPException
from ocd_api_rest.dtos.SaveDTOIn import SaveDTOIn
from ocd_api_rest.dtos.SaveDTOOut import SaveDTOOut
from ocd_api_rest.interfaces.AbcController import AbcController
from ocd_api_rest.services.SaveService import SaveService
from ocd_api_rest.shared.CurrentPlayer import CurrentPlayer
from ocd_api_rest.shared.FilterOption import FilterCondition, FilterGroup, FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

T = TypeVar("T")


class SaveController(AbcController[SaveDTOIn,SaveDTOOut]):
    """Exposes CRUD operations for ``/saves`` resources.

    Every route needs the ``Authorization: Bearer <token>`` header. A player
    only sees and changes the saves where they are ``id_player_1`` or ``id_player_2``;
    the others answer 404, as if they didn't exist. On a write, ``id_player_1`` is
    always the player of the token.

    A crash save (``is_crash``) is the copy of a game kept up to date by the autosave of
    the game, which is left when the game crashes; its ``id_base_save`` is the save the
    game was loaded from, and must be one of the player's saves.

    Attributes:
        router (ClassVar[APIRouter]): FastAPI router containing all save routes.
        _service (ClassVar[SaveService | None]): Shared service instance; created
            on first use.
    """

    router: ClassVar[APIRouter] = APIRouter()
    _service: ClassVar[SaveService | None] = None

    @classmethod
    def _get_service(cls) -> SaveService:
        """Builds once the shared service used by the routes.

        Returns:
            SaveService: Shared save service.
        """
        if cls._service is None:
            cls._service = SaveService()
        return cls._service

    @staticmethod
    def _require_result(result: T | None) -> T:
        """Converts an absent result into an HTTP 404 response.

        Args:
            result (T | None): Result that may be absent from the service.

        Returns:
            T: Verified non-null result.

        Raises:
            HTTPException: With status 404 if the result is ``None``.
        """
        if result is None:
            raise HTTPException(status_code=404, detail="Save not found")
        return result

    @staticmethod
    def _require_owned(players: tuple[int | None, int | None] | None, player_id: int) -> None:
        """Converts an absent save, or the save of other players, into a 404.

        Args:
            players (tuple[int | None, int | None] | None): ``(id_player_1, id_player_2)``
                of the save, or ``None`` if it does not exist.
            player_id (int): Identifier of the authenticated player.

        Raises:
            HTTPException: With status 404 if the save is absent or not theirs.
        """
        if players is None or player_id not in players:
            raise HTTPException(status_code=404, detail="Save not found")

    @staticmethod
    async def _checked_input(data: SaveDTOIn, player_id: int) -> SaveDTOIn:
        """Makes the player of the token player 1, and checks the base save of a crash save.

        Only a crash save has a base save, and it must be one of the player's saves.

        Args:
            data (SaveDTOIn): Save received from the client.
            player_id (int): Identifier of the authenticated player.

        Returns:
            SaveDTOIn: The save to write, with ``id_player_1`` set to the player.

        Raises:
            HTTPException: With status 404 if the base save is absent or not theirs.
        """
        base = data.id_base_save if data.is_crash else None
        if base is not None:
            SaveController._require_owned(
                await SaveController._get_service().players_of(base), player_id
            )
        return data.model_copy(update={"id_player_1": player_id, "id_base_save": base})

    @router.get("/{id}")
    @staticmethod
    async def get(id: int, player_id: CurrentPlayer) -> SaveDTOOut:
        """GET ``/saves/{id}`` returns a complete save.

        Args:
            id (int): Numeric save identifier.
            player_id (int): Identifier of the authenticated player.

        Returns:
            SaveDTOOut: Save metadata and content.

        Raises:
            HTTPException: 404 if absent, 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            save = SaveController._require_result(await SaveController._get_service().get(id))
            SaveController._require_owned((save.id_player_1, save.id_player_2), player_id)
            return save
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # note : on fait passer dirrectement les erreur à fastapi ? il les affiche dans les logs et donne une 500 dans tout les cas
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error

    # POST, not GET: the filters are a body, and browsers (Swagger) can't send a body with a GET.
    @router.post("/search")
    @staticmethod
    async def getAll(
        player_id: CurrentPlayer,
        filters: FilterOption | None = None,
    ) -> ResponcePage[SaveDTOOut]:
        """POST ``/saves/search`` returns a filtered and ordered page of the player's saves.

        Args:
            player_id (int): Identifier of the authenticated player.
            filters (FilterOption | None): Filter, ordering, and pagination options; uses defaults
                when absent. They are combined with "the player is id_player_1 or id_player_2".

        Returns:
            ResponcePage[SaveDTOOut]: Save page without content.
        
        Raises:
            HTTPException: 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            filter_option = filters if filters is not None else FilterOption()
            owned = FilterGroup(
                operator="OR",
                conditions=[
                    FilterCondition(field="id_player_1", value=str(player_id)),
                    FilterCondition(field="id_player_2", value=str(player_id)),
                ],
            )
            filter_option = filter_option.model_copy(update={
                "filters": owned if filter_option.filters is None else FilterGroup(
                    operator="AND", conditions=[owned, filter_option.filters]
                )
            })
            return SaveController._require_result(
                await SaveController._get_service().getAll(filter_option)
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error

    @router.post("/")
    @staticmethod
    async def create(data: SaveDTOIn, player_id: CurrentPlayer) -> SaveDTOOut:
        """POST ``/saves/`` creates metadata and the file.

        Args:
            data (SaveDTOIn): Name, second player, and content of the new save;
                ``id_player_1`` is replaced by the authenticated player.
            player_id (int): Identifier of the authenticated player.

        Returns:
            SaveDTOOut: Metadata of the created save.
        
        Raises:
            HTTPException: 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            checked = await SaveController._checked_input(data, player_id)
            return SaveController._require_result(
                await SaveController._get_service().create(checked)
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error

    @router.put("/{id}")
    @staticmethod
    async def update(id: int, data: SaveDTOIn, player_id: CurrentPlayer) -> SaveDTOOut:
        """PUT ``/saves/{id}`` updates the SQL row and S3 file.

        Args:
            id (int): Identifier of the save to update.
            data (SaveDTOIn): New metadata and content; ``id_player_1`` is replaced
                by the authenticated player.
            player_id (int): Identifier of the authenticated player.

        Returns:
            SaveDTOOut: Metadata of the updated save.
        
        Raises:
            HTTPException: 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            service = SaveController._get_service()
            SaveController._require_owned(await service.players_of(id), player_id)
            checked = await SaveController._checked_input(data, player_id)
            return SaveController._require_result(await service.update(id, checked))
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error

    @router.delete("/{id}")
    @staticmethod
    async def delete(id: int, player_id: CurrentPlayer) -> bool:
        """DELETE ``/saves/{id}`` deletes the file and then the SQL row.

        Args:
            id (int): Identifier of the save to delete.
            player_id (int): Identifier of the authenticated player.

        Returns:
            bool: ``True`` if the file and SQL row were deleted.
        
        Raises:
            HTTPException: 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            service = SaveController._get_service()
            SaveController._require_owned(await service.players_of(id), player_id)
            return SaveController._require_result(await service.delete(id))
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error