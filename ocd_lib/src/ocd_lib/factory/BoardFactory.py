from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class BoardFactory:
    """Create a board from the grids and the players of a game."""

    @staticmethod
    def create_new_game(grids: list[Grid], players: list[AbcPlayer]) -> Board:
        """
        Create the board of a new game.

        Args:
            grids (list[Grid]): The grids to play, in level order (for example from GridLoader).
            players (list[AbcPlayer]): The players of the game (for example from PlayerFactory).

        Returns:
            Board: A board without any map selected yet.

        Raises:
            ValueError: If there is no grid or no player.
        """
        if not grids:
            raise ValueError("A game needs at least one grid.")
        if not players:
            raise ValueError("A game needs at least one player.")
        return Board(grids=grids, players=players)
