"""State and rules of the New Game screen, independent from pygame."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from ocd_app.services.LocalCoopGameManagerService import LocalCoopGameManagerService
from ocd_app.view_models.BotDriver import BotDriver
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.CoopTurn import CoopTurn
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.entities.AbcPlayer import AbcPlayer

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager


class Difficulty(Enum):
    """The difficulties proposed to the players. The value is the label shown on the button."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    PERSONALIZED = "personalized"


@dataclass(frozen=True)
class NewGameConfig:
    """
    The validated choices needed to start a game.

    Attributes:
        characters (tuple[str, ...]): The character of each player, in player order.
        difficulty (Difficulty): The chosen difficulty.
        custom_file (Path | None): The map file, only for the personalized difficulty.
        bot (bool): Whether the bot plays the game while the player watches it.
        bot_partner (bool): Whether a bot plays player 2 with the player (solo screen only).
    """

    characters: tuple[str, ...]
    difficulty: Difficulty
    custom_file: Path | None
    bot: bool = False
    bot_partner: bool = False


class NewGameViewModel:
    """
    The choices made on the New Game screen. It knows nothing about pygame.

    Attributes:
        CHARACTERS (tuple[str, ...]): The characters a player can choose (names known by PlayerFactory).
        MAX_PLAYERS (int): The maximum number of players of a game.
        player_count (int): The number of players of the screen (1 solo, 2 co-op online).
        character_indices (list[int]): The index in CHARACTERS chosen by each player (the bot partner included).
        bot_partner (bool): Whether a bot plays player 2 with the player (solo screen only).
        difficulty (Difficulty): The chosen difficulty.
        custom_file (Path | None): The map file chosen for the personalized difficulty.
        navigation_manager (NavigationManager | None): Used to go back to the menu (None in some tests).

    Methods:
        cycle_character(self, player: int, step: int) -> None:
            Choose the previous or next character of a player.
        select_difficulty(self, difficulty: Difficulty) -> None:
            Choose a difficulty.
        set_custom_file(self, path: Path) -> None:
            Remember the map file of the personalized difficulty.
        build_config(self) -> NewGameConfig:
            Get the validated choices.
        toggle_bot(self) -> None:
            Let the bot play the game, or the player again.
        toggle_bot_partner(self) -> None:
            Add a bot as player 2, or remove it.
        build_bot_driver(self, game: GameManager, turn: CoopTurn | None = None) -> BotDriver | None:
            The bot that plays the new game.
        build_partner(self) -> BotPlayer:
            The bot partner, player 2.
        back(self) -> None:
            Go back to the main menu.
    """

    CHARACTERS = ("PlayerBase", "Barbarian", "Paladin", "Ranger", "Witch")
    MAX_PLAYERS = 2

    def __init__(self, player_count: int = 1, navigation_manager: NavigationManager | None = None) -> None:
        """
        Create the view model: every player starts with the first character, on the easy difficulty.

        Args:
            player_count (int): The number of players of the game (1 solo, 2 co-op).
            navigation_manager (NavigationManager | None): Used to go back to the menu.

        Raises:
            ValueError: If the number of players is not between 1 and MAX_PLAYERS.
        """
        if not 1 <= player_count <= self.MAX_PLAYERS:
            raise ValueError(f"A game has 1 to {self.MAX_PLAYERS} players.")
        self.player_count = player_count
        # Une place par joueur possible : en solo, la seconde garde le personnage du bot partenaire
        self.character_indices = [0] * self.MAX_PLAYERS
        self.difficulty = Difficulty.EASY
        self.custom_file: Path | None = None
        self.navigation_manager = navigation_manager
        self.bot = False
        self.bot_partner = False

    @property
    def game_player_count(self) -> int:
        """The number of players of the game: the ones of the screen, and the bot partner."""
        return self.player_count + (1 if self.bot_partner else 0)

    @property
    def characters(self) -> tuple[str, ...]:
        """The name of the character chosen by each player, in player order (the bot partner last)."""
        return tuple(self.CHARACTERS[index] for index in self.character_indices[: self.game_player_count])

    @property
    def can_add_bot_partner(self) -> bool:
        """Whether a bot can play player 2: in solo only (the player, or the bot, plays player 1)."""
        return self.player_count == 1

    @property
    def partner_label_key(self) -> str:
        """The translation key of the button that adds or removes the bot partner."""
        return "new_game_remove_bot" if self.bot_partner else "new_game_add_bot"

    @property
    def map_folder(self) -> str:
        """The folder of the maps: the ones for two players once a bot partner is added."""
        return "twoPlayer" if self.game_player_count > 1 else "onePlayer"

    def toggle_bot_partner(self) -> None:
        """Add a bot as player 2 (with its own character), or remove it."""
        if not self.can_add_bot_partner:
            return
        self.bot_partner = not self.bot_partner

    @property
    def can_choose_bot(self) -> bool:
        """Whether the bot can play the game: in solo only (any character and difficulty: it plays
        with the genome of the character, and reads the monsters of the map)."""
        return self.player_count == 1

    @property
    def player_label_key(self) -> str:
        """The translation key of the button that chooses who plays player 1: the player or the bot."""
        return "new_game_ai" if self.bot else "new_game_human"

    def toggle_bot(self) -> None:
        """Let the bot play the game, or the player again."""
        if not self.can_choose_bot:
            return
        self.bot = not self.bot

    @property
    def needs_custom_file(self) -> bool:
        """Whether the chosen difficulty requires a map file."""
        return self.difficulty is Difficulty.PERSONALIZED

    @property
    def can_start(self) -> bool:
        """Whether the current choices are enough to start a game."""
        return not self.needs_custom_file or self.custom_file is not None

    def cycle_character(self, player: int, step: int) -> None:
        """
        Choose the previous or next character of a player, wrapping around the list.

        Args:
            player (int): The index of the player (0 for the first one).
            step (int): The number of characters to move, negative to go backwards.
        """
        self.character_indices[player] = (self.character_indices[player] + step) % len(
            self.CHARACTERS
        )

    def select_difficulty(self, difficulty: Difficulty) -> None:
        """
        Choose a difficulty.

        Args:
            difficulty (Difficulty): The difficulty to play.
        """
        self.difficulty = difficulty

    def set_custom_file(self, path: Path) -> None:
        """
        Remember the map file chosen for the personalized difficulty.

        Args:
            path (Path): The map file.
        """
        self.custom_file = path

    def back(self) -> None:
        """Go back to the main menu, without keeping the choices."""
        if self.navigation_manager is None:
            return
        # Imported here: the home screen opens this screen.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)

    def build_config(self) -> NewGameConfig:
        """
        Get the validated choices.

        Returns:
            NewGameConfig: The choices needed to start the game.

        Raises:
            ValueError: If the difficulty is personalized and no map file has been chosen.
        """
        if not self.can_start:
            raise ValueError("A personalized game needs a map file.")
        file = self.custom_file if self.needs_custom_file else None
        return NewGameConfig(self.characters, self.difficulty, file, self.bot, self.bot_partner)

    def build_bot_driver(self, game: GameManager, turn: CoopTurn | None = None) -> BotDriver | None:
        """
        The bot that plays player 1 of the new game, with the genome shipped with the game for the
        class of the player (trained with its skill), the opener of the duo couple with a bot partner.

        Args:
            game (GameManager): The new game of the library.
            turn (CoopTurn | None): The order of the turns, with a bot partner. Default: None

        Returns:
            BotDriver | None: The bot, None if the player plays.
        """
        if not self.bot:
            return None
        name = game.board.players[0].name
        genome = Genome.for_duo_player(name, 0) if self.bot_partner else Genome.for_player(name)
        return BotDriver(BotPlayer(genome), game, turn=turn)

    def build_partner(self) -> BotPlayer:
        """The bot partner (player 2), with the finisher of the duo couple of its character (its solo genome while there is none)."""
        return LocalCoopGameManagerService.partner_for(self.characters[1])

    def build_players(self) -> list[AbcPlayer]:
        """Create the selected players with the default starting statistics."""
        return [
            PlayerFactory.create_default(character)
            for character in self.characters
        ]
