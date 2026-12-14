"""The game seen by the game screen: its current level and the player of the screen."""

from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateRollDice import StateRollDice


class GameContext:
    """
    The game seen by the game screen, shared by the parts of GameViewModel: the current level,
    its map and its monster, the player of the screen, and where the game is.

    Attributes:
        game_manager (IGameManagerService): The game.
        level (int): The index of the current level, from 0.
        current_map (Map): The map of the current level.
        monster (AbcEntity): The monster shown in the monster panel.
        player_index (int): The index of the player of the screen in the map.
        player (AbcPlayer): The player played on this screen.

    Methods:
        is_state_active(self, state_type: type[AbcState]) -> bool:
            Whether the game is in a state.
        is_my_action_turn(self) -> bool:
            Whether the player of the screen moves and attacks now.
        is_bot_game (property) -> bool:
            Whether a bot plays this game while the player watches it.
        is_spectating (property) -> bool:
            Whether the player is dead in multiplayer: it watches the other one until the next level.
        my_dice_phase (property) -> str | None:
            In multiplayer, where the player is in the phase of the dice.
        partner (property) -> AbcPlayer | None:
            The other player, in multiplayer.
        follow_level(self) -> bool:
            Follow the game to its current level.
    """

    def __init__(self, game_manager: IGameManagerService) -> None:
        """
        Read the current level of the game.

        Args:
            game_manager (IGameManagerService): The game.

        Raises:
            ValueError: If the game has no current map, or the map has no monster or no player.
        """
        self.game_manager = game_manager
        game_map = game_manager.board().current_map
        level = game_manager.board().current_map_index
        if game_map is None or level is None:
            raise ValueError("A game view requires a current map.")
        if not game_map.monsters:
            raise ValueError("A game view requires a map with a monster.")
        if not game_map.players:
            raise ValueError("A game view requires a map with a player.")

        self.level: int = level
        self.current_map: Map = game_map
        self.monster: AbcEntity = game_map.monsters[0]
        self.player_index = game_manager.player_index
        self.player: AbcPlayer = (
            game_map.players[self.player_index]
            if 0 <= self.player_index < len(game_map.players)
            else game_map.players[0]
        )

    def is_state_active(self, state_type: type[AbcState]) -> bool:
        """
        Return whether a state-specific action can currently be used.

        Args:
            state_type (type[AbcState]): The state to check.

        Returns:
            bool: True if the game is in this state.
        """
        return isinstance(self.game_manager.state(), state_type)

    def is_my_action_turn(self) -> bool:
        """True si c'est au joueur local de se déplacer/attaquer (toujours True en solo)."""
        if not self.game_manager.is_multiplayer:
            return True
        return self.game_manager.active_player_index == self.player_index

    @property
    def is_bot_game(self) -> bool:
        """Whether a bot plays this game while the player watches it."""
        return self.game_manager.bot_driver is not None

    @property
    def is_spectating(self) -> bool:
        """Whether the player is dead in multiplayer: it watches until the heal of the next level."""
        return self.game_manager.is_multiplayer and self.player.hp <= 0

    @property
    def my_dice_phase(self) -> str | None:
        """En multijoueur pendant la phase de dés : 'ROLL', 'ASSIGN' ou 'WAITING'."""
        gm = self.game_manager
        if not gm.is_multiplayer:
            return None
        if not (self.is_state_active(StateRollDice) or self.is_state_active(StateAssignDice)):
            return None
        if self.player_index not in gm.rolled_players:
            return "ROLL"
        if self.player_index not in gm.assigned_players:
            return "ASSIGN"
        return "WAITING"

    @property
    def partner(self) -> AbcPlayer | None:
        """Retourne l'entité du coéquipier en multijoueur, ou None en solo."""
        players = self.current_map.players
        if len(players) <= 1:
            return None
        partner_idx = 1 - self.player_index
        return players[partner_idx] if 0 <= partner_idx < len(players) else None

    def follow_level(self) -> bool:
        """
        Follow the game to its current level (a state of the server, a reward chosen): its map,
        its monster and the player on it.

        Returns:
            bool: True if the level changed.
        """
        board = self.game_manager.board()
        new_level, new_map = board.current_map_index, board.current_map
        if new_level is None or new_map is None or new_level == self.level:
            return False
        self.level = new_level
        self.current_map = new_map
        if new_map.monsters:
            self.monster = new_map.monsters[0]
        if 0 <= self.player_index < len(new_map.players):
            self.player = new_map.players[self.player_index]
        return True
