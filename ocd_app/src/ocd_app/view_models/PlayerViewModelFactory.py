"""Choose the view model of the player of the game screen from their character."""

from typing import ClassVar

from ocd_app.services.IGameManagerService import IGameManagerService
from ocd_app.view_models.BarbarianPlayerViewModel import BarbarianPlayerViewModel
from ocd_app.view_models.PlayerViewModel import PlayerViewModel
from ocd_app.view_models.RangerPlayerViewModel import RangerPlayerViewModel
from ocd_app.view_models.RerollPlayerViewModel import RerollPlayerViewModel
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.playerType.Barbarian import Barbarian
from ocd_lib.models.entities.playerType.Ranger import Ranger
from ocd_lib.models.entities.playerType.Witch import Witch


class PlayerViewModelFactory:
    """
    Create the view model matching the character of a player.

    Methods:
        create(cls, game_manager: IGameManagerService, player_index: int) -> PlayerViewModel:
            The view model of the player, PlayerViewModel for a character without a skill on the screen.
    """

    _view_models: ClassVar[dict[type[AbcPlayer], type[PlayerViewModel]]] = {
        Witch: RerollPlayerViewModel,
        Barbarian: BarbarianPlayerViewModel,
        Ranger: RangerPlayerViewModel,
    }

    @classmethod
    def create(cls, game_manager: IGameManagerService, player_index: int) -> PlayerViewModel:
        """
        Create the view model of a player from their character.

        Args:
            game_manager (IGameManagerService): The game.
            player_index (int): The index of the player on the current map.

        Returns:
            PlayerViewModel: The view model of the character (the base one for the others).

        Raises:
            ValueError: If the game has no current map.
        """
        current_map = game_manager.board().current_map
        if current_map is None:
            raise ValueError("The game has no current map.")
        player = current_map.players[player_index]
        view_model = cls._view_models.get(type(player), PlayerViewModel)
        return view_model(game_manager, player_index)
