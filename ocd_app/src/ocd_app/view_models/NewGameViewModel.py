"""State and rules of the New Game screen, independent from pygame."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from ocd_app.services.Config import Config
from ocd_app.view_models.BotDriver import BotDriver
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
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
    """

    characters: tuple[str, ...]
    difficulty: Difficulty
    custom_file: Path | None
    bot: bool = False


class NewGameViewModel:
    """
    The choices made on the New Game screen. It knows nothing about pygame.

    Attributes:
        CHARACTERS (tuple[str, ...]): The characters a player can choose (names known by PlayerFactory).
        MAX_PLAYERS (int): The maximum number of players of a game.
        player_count (int): The number of players of the game.
        character_indices (list[int]): The index in CHARACTERS chosen by each player.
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
        build_bot_driver(self, game: GameManager) -> BotDriver | None:
            The bot that plays the new game.
        back(self) -> None:
            Go back to the main menu.
    """

    CHARACTERS = ("PlayerBase", "Barbarian", "Paladin", "Ranger", "Witch")
    # Le bot n'a été entraîné qu'en solo, sur la carte Medium, avec le personnage de base
    BOT_CHARACTER = "PlayerBase"
    BOT_DIFFICULTY = Difficulty.MEDIUM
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
        self.character_indices = [0] * player_count
        self.difficulty = Difficulty.EASY
        self.custom_file: Path | None = None
        self.navigation_manager = navigation_manager
        self.bot = False

    @property
    def characters(self) -> tuple[str, ...]:
        """The name of the character chosen by each player, in player order (the bot's one for the bot)."""
        if self.bot:
            return (self.BOT_CHARACTER,)
        return tuple(self.CHARACTERS[index] for index in self.character_indices)

    @property
    def can_choose_bot(self) -> bool:
        """Whether the bot can play the game: in solo only."""
        return self.player_count == 1

    @property
    def player_label(self) -> str:
        """The text of the button that chooses who plays."""
        return "Player : AI" if self.bot else "Player : Human"

    def toggle_bot(self) -> None:
        """Let the bot play the game (on its training difficulty), or the player again."""
        if not self.can_choose_bot:
            return
        self.bot = not self.bot
        if self.bot:
            self.difficulty = self.BOT_DIFFICULTY
            self.custom_file = None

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
        if self.bot:
            return
        self.character_indices[player] = (self.character_indices[player] + step) % len(
            self.CHARACTERS
        )

    def select_difficulty(self, difficulty: Difficulty) -> None:
        """
        Choose a difficulty.

        Args:
            difficulty (Difficulty): The difficulty to play.
        """
        if self.bot:
            return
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
        return NewGameConfig(self.characters, self.difficulty, file, self.bot)

    def build_bot_driver(self, game: GameManager) -> BotDriver | None:
        """
        The bot that plays the new game, with the genome of Config.BOT_GENOME_FILE, or if it is
        empty the one shipped with the game for the class of the player (trained with its skill).

        Args:
            game (GameManager): The new game of the library.

        Returns:
            BotDriver | None: The bot, None if the player plays.
        """
        if not self.bot:
            return None
        if Config.BOT_GENOME_FILE:
            genome = Genome.from_file(Path(Config.BOT_GENOME_FILE))
        else:
            genome = Genome.for_player(game.board.players[0].name)
        return BotDriver(BotPlayer(genome), game)

    def build_players(self) -> list[AbcPlayer]:
        """Create the selected players with the default starting statistics."""
        return [
            PlayerFactory.create_default(character)
            for character in self.characters
        ]
