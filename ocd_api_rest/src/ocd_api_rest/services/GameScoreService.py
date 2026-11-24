"""Application service for creating and managing game scores."""

from ocd_api_rest.dtos.GameScoreDTOIn import GameScoreDTOIn
from ocd_api_rest.dtos.GameScoreDTOOut import GameScoreDTOOut
from ocd_api_rest.entitys.GameScoreEntity import GameScore
from ocd_api_rest.interfaces.AbcService import AbcService
from ocd_api_rest.repositorys.LeaderBoardRepository import GameScoreRepository
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage


class GameScoreService(AbcService[GameScoreDTOIn,GameScoreDTOOut,GameScore]):
    """Coordinates game score persistence and DTO conversion.

    Attributes:
        _game_score_repository (GameScoreRepository): SQL repository containing
            persisted game scores.
    """

    def __init__(self, game_score_repository: GameScoreRepository | None = None) -> None:
        """Injects a repository or creates the default implementation.

        Args:
            game_score_repository (GameScoreRepository | None): Injectable
                repository; creates a ``GameScoreRepository`` by default.
        """
        self._game_score_repository = (
            game_score_repository if game_score_repository is not None else GameScoreRepository()
        )


    @staticmethod
    def _to_dto(game_score: GameScore) -> GameScoreDTOOut:
        """Converts a persisted game score to its public DTO.

        Args:
            game_score (GameScore): Persisted score with its identifier.

        Returns:
            GameScoreDTOOut: Public representation of the score.

        Raises:
            RuntimeError: If the score has no identifier.
        """
        if game_score.id is None:
            raise RuntimeError(f"The id of the GameScore is None")
        return GameScoreDTOOut(
            id=game_score.id,
            score=game_score.score,
            date=game_score.date,
            player1=game_score.id_player_1,
            player2=game_score.id_player_2
        )

    async def players_of(self, id: int) -> tuple[int | None, int | None] | None:
        """Returns the players attached to a score, if it exists."""
        score = await self._game_score_repository.get(id)
        if score is None:
            return None
        return score.id_player_1, score.id_player_2

    async def get(self, id: int) -> GameScoreDTOOut | None:
        """Finds a game score by its identifier.

        Args:
            id (int): Game score identifier.

        Returns:
            GameScoreDTOOut | None: Score DTO, or ``None`` if it does not exist.
        """
        score = await self._game_score_repository.get(id)
        if score is None:
            return None
        return self._to_dto(score)

    async def getAll(self, filters: FilterOption) -> ResponcePage[GameScoreDTOOut]:
        """Lists game scores using filtering, ordering, and pagination.

        Args:
            filters (FilterOption): Query options forwarded to the repository.

        Returns:
            ResponcePage[GameScoreDTOOut]: Page of public score DTOs.

        Raises:
            RuntimeError: If a returned score has no identifier.
        """
        scores = await self._game_score_repository.getAll(filters)

        return ResponcePage[GameScoreDTOOut](
            page = scores.page,
            total_page=scores.total_page,
            data=[self._to_dto(score) for score in scores.data]
        )

    async def create(self, data: GameScoreDTOIn) -> GameScoreDTOOut:
        """Persists a new game score.

        Args:
            data (GameScoreDTOIn): Score, date, and optional player identifiers.

        Returns:
            GameScoreDTOOut: Created score with its generated identifier.

        Raises:
            RuntimeError: If the repository does not return an identifier.
        """
        score = GameScore(
            score=data.score,
            date=data.date,
            id_player_1=data.player1,
            id_player_2=data.player2
        )

        score = await self._game_score_repository.create(score)
        if score.id is None:
            raise RuntimeError(f"The id of the GameScore is None")

        return self._to_dto(score)

    async def update(self, id: int, data: GameScoreDTOIn) -> GameScoreDTOOut:
        """Replaces the persistent fields of an existing game score.

        Args:
            id (int): Identifier of the score to update.
            data (GameScoreDTOIn): New score, date, and player identifiers.

        Returns:
            GameScoreDTOOut: Updated score.

        Raises:
            ValueError: If no score matches ``id``.
            RuntimeError: If the repository does not return an identifier.
        """
        score = await self._game_score_repository.get(id)
        if score is None:
            raise ValueError(f"GameScore {id} doesn't existe")

        score.score = data.score
        score.date = data.date
        score.player1 = data.player1
        score.player2 = data.player2

        score = await self._game_score_repository.update(id, score)
        if score.id is None:
            raise RuntimeError(f"The id of the GameScore is None")

        return self._to_dto(score)

    async def delete(self, id: int):
        """Deletes a game score by its identifier.

        Args:
            id (int): Identifier of the score to delete.

        Returns:
            bool: ``True`` if a score was deleted, otherwise ``False``.

        Raises:
            ValueError: If no score matches ``id``.
        """
        score = await self._game_score_repository.get(id)
        if score is None:
            raise ValueError(f"GameScore {id} doesn't existe")

        return await self._game_score_repository.delete(id)

    