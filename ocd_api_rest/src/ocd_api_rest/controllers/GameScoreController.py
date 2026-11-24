"""FastAPI routes for managing authenticated players' game scores."""

from typing import ClassVar, TypeVar

from fastapi import APIRouter, HTTPException
from ocd_api_rest.dtos.GameScoreDTOIn import GameScoreDTOIn
from ocd_api_rest.dtos.GameScoreDTOOut import GameScoreDTOOut
from ocd_api_rest.interfaces.AbcController import AbcController
from ocd_api_rest.services.GameScoreService import GameScoreService
from ocd_api_rest.shared.CurrentPlayer import CurrentPlayer
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

T = TypeVar("T")


class GameScoreController(AbcController[GameScoreDTOIn, GameScoreDTOOut]):
    """Exposes CRUD operations for scores owned by the authenticated player."""

    router: ClassVar[APIRouter] = APIRouter()
    _service: ClassVar[GameScoreService | None] = None

    @classmethod
    def _get_service(cls) -> GameScoreService:
        if cls._service is None:
            cls._service = GameScoreService()
        return cls._service

    @staticmethod
    def _require_result(result: T | None) -> T:
        if result is None:
            raise HTTPException(status_code=404, detail="Game score not found")
        return result

    @staticmethod
    def _require_owned(
        players: tuple[int | None, int | None] | None,
        player_id: int,
    ) -> None:
        if players is None or player_id not in players:
            raise HTTPException(status_code=404, detail="Game score not found")

    @router.get("/{id}")
    @staticmethod
    async def get(id: int, player_id: CurrentPlayer) -> GameScoreDTOOut:
        try:
            score = GameScoreController._require_result(
                await GameScoreController._get_service().get(id)
            )
            return score
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @router.post("/search")
    @staticmethod
    async def getAll(
        player_id: CurrentPlayer,
        filters: FilterOption | None = None,
    ) -> ResponcePage[GameScoreDTOOut]:
        try:
            return GameScoreController._require_result(
                await GameScoreController._get_service().getAll(
                    (filters if filters is not None else FilterOption())
                )
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @router.post("/")
    @staticmethod
    async def create(data: GameScoreDTOIn, player_id: CurrentPlayer) -> GameScoreDTOOut:
        try:
            return GameScoreController._require_result(
                await GameScoreController._get_service().create(
                    data.model_copy(update={"player1": player_id})
                )
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @router.put("/{id}")
    @staticmethod
    async def update(
        id: int,
        data: GameScoreDTOIn,
        player_id: CurrentPlayer,
    ) -> GameScoreDTOOut:
        try:
            service = GameScoreController._get_service()
            GameScoreController._require_owned(await service.players_of(id), player_id)
            return GameScoreController._require_result(
                await service.update(id, data.model_copy(update={"player1": player_id}))
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @router.delete("/{id}")
    @staticmethod
    async def delete(id: int, player_id: CurrentPlayer) -> bool:
        try:
            service = GameScoreController._get_service()
            GameScoreController._require_owned(await service.players_of(id), player_id)
            return GameScoreController._require_result(await service.delete(id))
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error