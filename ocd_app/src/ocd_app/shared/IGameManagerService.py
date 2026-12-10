"""What the views need from a game, so they can be tested without the real game manager."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import TYPE_CHECKING

from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateRollDice import StateRollDice

if TYPE_CHECKING:
    from ocd_app.services.AutoSave import AutoSave
    from ocd_app.view_models.BotDriver import BotDriver


class IGameManagerService(ABC):
    """
    The game seen by the application: its board, its state, the actions and the save.

    The real implementation is LibGameManagerService; the tests use FakeGameManagerService.

    Attributes:
        save_id (int | None): The save of this game in the API, None until it is saved.
        crash_id (int | None): The crash copy of this game in the API (autosave), None until written.
        auto_save (AutoSave | None): The autosave of the game, kept with it between its screens.
        bot_driver (BotDriver | None): The bot that plays this game while the player watches, None
            when the player plays. Kept with the game between its screens.
        synced (bool): Whether the game can be shown: False until the game server sent its first
            state (multiplayer), always True for a game played on this computer.

    Methods:
        next(self) -> None:
            Advance the game state to the next turn.
        execute(self, action: IAction) -> None:
            Execute an action in the current game state.
        reverse(self, number: int = -1):
            Allow the user to reverse action that he have executed.
        board(self) -> Board:
            Return the current game board.
        state(self) -> AbcState:
            Return the current state of the game.
        serialise(self) -> str:
            Return the JSON of the current game.
        game_id(self) -> str:
            Return the identifier of the game.
        turn_save(self) -> str | None:
            The JSON of the game at the start of the current turn, for its crash copy.
    """

    @abstractmethod
    def next(self) -> None:
        """Advance the game state to the next turn."""

    @abstractmethod
    def execute(self, action: IAction):
        """
        Execute an action in the current game state.

        Args:
            action (IAction): The action to be executed.
        """

    @abstractmethod
    def can_reverse(self, player: int, number: int = -1) -> bool:
        """
        Tell if the action(s) can be reversed.

        Args:
            player: The player that is willing to undo the action
            number: The number of action, if -1 it will reverse all actions. default : -1
        
        Returns:
            bool: If it can be reversed.
        """

    @abstractmethod
    def reverse(self, number: int = -1):
        """
        Allow the user to reverse action that he have executed.
        It will reverse from the last one to the old one.

        Args:
            number: The number of action, if -1 it will reverse all actions. default : -1
        """

    
    @abstractmethod
    def board(self) -> Board:
        """Return the current game board."""

    @abstractmethod
    def state(self) -> AbcState:
        """Return the current state of the game."""
    save_id: int | None = None
    crash_id: int | None = None
    auto_save: AutoSave | None = None
    bot_driver: BotDriver | None = None
    synced: bool = True

    @abstractmethod
    def serialise(self) -> str:
        """Return the JSON of the current game, to save it."""

    @abstractmethod
    def game_id(self) -> str:
        """Return the identifier of the game, which names its save."""

    def turn_save(self) -> str | None:
        """
        The JSON of the game between two turns, written in its crash copy.

        A saved game starts again before the dice, so the game is written once the monsters
        have played (StateMonster) or before the dice are rolled (StateRollDice).

        Returns:
            str | None: The game between two turns while a player is alive, else None.
        """
        current_map = self.board().current_map
        if not isinstance(self.state(), (StateMonster, StateRollDice)) or current_map is None:
            return None
        if not any(player.hp > 0 for player in current_map.players):
            return None  # the game is over
        return self.serialise()

    # --- Propriétés et méthodes de session (solo par défaut, surchargées en multijoueur) ---

    @property
    def is_multiplayer(self) -> bool:
        """True if the game is synchronized over a network session."""
        return False

    @property
    def player_index(self) -> int:
        """Index of the local player on the board (0 in single-player)."""
        return 0

    @property
    def active_player_index(self) -> int:
        """Index of the player whose turn it currently is."""
        return 0

    @property
    def rolled_players(self) -> list[int]:
        """Indices of players who have rolled their dice this turn."""
        return []

    @property
    def assigned_players(self) -> list[int]:
        """Indices of players who have assigned their dice this turn."""
        return []

    @property
    def rewarded_players(self) -> list[int]:
        """Indices of players who have chosen their reward of the end of level."""
        return []

    @property
    def player_pseudos(self) -> list[str]:
        """The pseudos of the players, in player order, as the game server knows them (multiplayer)."""
        return []

    def consume_dirty(self) -> bool:
        """Return True once if remote state changed since last check."""
        return False

    def set_on_state_updated(self, callback: Callable[[], None] | None) -> None:
        """Enregistre un callback déclenché lorsqu'une mise à jour réseau est reçue."""
        return

    @property
    def is_reconnecting(self) -> bool:
        """Whether the connection to the game server is cut and coming back (multiplayer)."""
        return False

    @property
    def has_ended(self) -> bool:
        """True once the other player has left the game (multiplayer): the game can't go on."""
        return False

    @property
    def has_partner_bot(self) -> bool:
        """Whether player 2 is a bot played on this computer (local game with a bot partner)."""
        return False

    def play_partner_bot(self) -> None:
        """Play the next step of the bot partner, if there is one and it is its turn."""
        return

    def leave(self) -> None:
        """Leave the game; in multiplayer, the other player is sent back to the menu."""
        return

    def restart(self) -> None:
        """Start the same game again once it is over (multiplayer, player 1: for both players)."""
        return
