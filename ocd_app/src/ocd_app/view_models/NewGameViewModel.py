"""State and rules of the New Game screen, independent from pygame."""

from __future__ import annotations

import json
import logging
import subprocess
from ctypes import ArgumentError
from dataclasses import dataclass
from enum import Enum, auto
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import httpx
from ocd_app.services.FileDialogService import FileDialogService
from ocd_app.services.GameId import new_bot_game_id, new_game_id
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.services.LocalCoopGameManagerService import LocalCoopGameManagerService
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Observable import Observable, Readable, computed
from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.RemoteGameLauncher import RemoteGameLauncher
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.CoopTurn import CoopTurn
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.entities.AbcPlayer import AbcPlayer

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager
    from ocd_app.shared.IGameManagerService import IGameManagerService

# Shown in the terminal of the game (WARNING and above, without any logging configuration).
logger = logging.getLogger(__name__)

# What a map no game can be built from raises: unreadable, not JSON, nested too deep, not a map...
INVALID_MAP_ERRORS = (OSError, ValueError, TypeError, KeyError, IndexError, RecursionError, ArgumentError)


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


class NewGameNotice(Enum):
    """The messages the screen can show. The view translates them (the view model knows no text)."""

    INVALID_MAP_FILE = auto()
    FILE_DIALOG_FAILED = auto()
    CREATION_ERROR = auto()
    ONLY_LEADER = auto()
    WAITING_FOR_LEADER = auto()


@dataclass(frozen=True)
class NewGameMessage:
    """
    A message of the screen: what went wrong, or what the guest of a party waits for.

    Attributes:
        notice (NewGameNotice | None): The message (None: no message).
    """

    notice: NewGameNotice | None = None

    @property
    def error(self) -> bool:
        """Whether it is an error (shown in red), not just information."""
        return self.notice is not None and self.notice is not NewGameNotice.WAITING_FOR_LEADER


NO_MESSAGE = NewGameMessage()


class NewGameViewModel:
    """
    The choices made on the New Game screen, and the start of the game. It knows nothing about pygame.

    In solo (player_count=1), the game is played on this computer, with a bot partner as player 2 if
    one is added; the bot may also play player 1 while the player watches. In co-op
    (player_count=2), the choices are shared with the party through the lobby, followed while the
    screen is shown (``tasks``): each player chooses their own character, and only the leader
    starts the game on the game server.

    Attributes:
        CHARACTERS (tuple[str, ...]): The characters a player can choose (names known by PlayerFactory).
        MAX_PLAYERS (int): The maximum number of players of a game.
        player_count (int): The number of players of the screen (1 solo, 2 co-op online).
        navigation_manager (NavigationManager | None): Used to open the game or the menu (None in some tests).
        tasks (Tasks): The file dialog, the launch of the game and the lobby (cancelled with the view).
        character_indices (Observable[tuple[int, ...]]): The index in CHARACTERS chosen by each
            player (the bot partner included).
        difficulty (Observable[Difficulty]): The chosen difficulty.
        custom_file (Observable[Path | None]): The map file chosen for the personalized difficulty.
        bot (Observable[bool]): Whether the bot plays player 1 while the player watches (solo only).
        bot_partner (Observable[bool]): Whether a bot plays player 2 with the player (solo only).
        members (Observable[tuple[str, ...]]): The pseudos of the party, in player order (co-op).
        my_slot (Observable[int]): The player of this computer, in the party (0 in solo).
        is_leader (Observable[bool]): Whether this player starts the game (always in solo).
        error (Observable[NewGameMessage]): What went wrong last (NO_MESSAGE: nothing).
        message (Readable[NewGameMessage]): What the screen says: the error, or what the guest waits for.
        choosing_file (Observable[bool]): Whether the file dialog is open: the screen waits for it.
        launching (Observable[bool]): Whether the game server is opening the game (co-op).
        can_start (Readable[bool]): Whether the choices are enough to start a game.
        start_shown (Readable[bool]): Whether this player can start the game now.
        map_from_leader (Readable[bool]): Whether the personalized map comes from the leader (the guest of a party).

    Methods:
        choose_character(self, player: int, step: int) -> None:
            Choose the previous or next character of a player (own row only in co-op, told to the party).
        choose_difficulty(self, difficulty: Difficulty) -> None:
            Choose a difficulty (leader only in co-op): a map file is asked for the personalized one.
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
        start(self) -> None:
            Start the game.
        enter_multiplayer_game(self, ready_event: dict[str, Any]) -> None:
            Open the game the game server opened for the party.
        back(self) -> None:
            Go back to the main menu.
    """

    CHARACTERS = ("PlayerBase", "Barbarian", "Paladin", "Ranger", "Witch")
    MAX_PLAYERS = 2

    def __init__(self, player_count: int = 1, navigation_manager: NavigationManager | None = None) -> None:
        """
        Create the view model: every player starts with the first character, on the easy difficulty.
        In co-op, the default character is sent to the party and the lobby is followed.

        Args:
            player_count (int): The number of players of the game (1 solo, 2 co-op).
            navigation_manager (NavigationManager | None): Used to open the game or the menu.

        Raises:
            ValueError: If the number of players is not between 1 and MAX_PLAYERS.
        """
        if not 1 <= player_count <= self.MAX_PLAYERS:
            raise ValueError(f"A game has 1 to {self.MAX_PLAYERS} players.")
        self.player_count = player_count
        self.navigation_manager = navigation_manager
        self.tasks = Tasks()
        # Une place par joueur possible : en solo, la seconde garde le personnage du bot partenaire
        self.character_indices: Observable[tuple[int, ...]] = Observable((0,) * self.MAX_PLAYERS)
        self.difficulty = Observable(Difficulty.EASY)
        self.custom_file: Observable[Path | None] = Observable(None)
        self._previous_difficulty = Difficulty.EASY  # the one to bring back if no map file is chosen
        self.bot = Observable(False)
        self.bot_partner = Observable(False)
        self.members: Observable[tuple[str, ...]] = Observable(())
        self.my_slot = Observable(0)
        self.is_leader = Observable(True)
        self.error = Observable(NO_MESSAGE)
        self.choosing_file = Observable(False)
        self.launching = Observable(False)
        self.message: Readable[NewGameMessage] = computed(self._message, self.error, self.is_leader)
        self.can_start: Readable[bool] = computed(
            lambda: self.difficulty.value is not Difficulty.PERSONALIZED or self.custom_file.value is not None,
            self.difficulty,
            self.custom_file,
        )
        self.start_shown: Readable[bool] = computed(
            lambda: self.can_start.value and self.is_leader.value, self.can_start, self.is_leader
        )
        self.map_from_leader: Readable[bool] = computed(
            lambda: self.is_multiplayer and not self.is_leader.value, self.is_leader
        )
        if self.is_multiplayer:
            self._follow_the_lobby()

    # --- the players ---------------------------------------------------------------

    @property
    def is_multiplayer(self) -> bool:
        """Whether the game is played with the party (co-op online)."""
        return self.player_count > 1

    @property
    def game_player_count(self) -> int:
        """The number of players of the game: the ones of the screen, and the bot partner."""
        return self.player_count + (1 if self.bot_partner.value else 0)

    @property
    def characters(self) -> tuple[str, ...]:
        """The name of the character chosen by each player, in player order (the bot partner last)."""
        return tuple(self.CHARACTERS[index] for index in self.character_indices.value[: self.game_player_count])

    def character_of(self, player: int) -> str:
        """The name of the character chosen by a player (the bot partner too, even when not added)."""
        return self.CHARACTERS[self.character_indices.value[player]]

    @property
    def can_add_bot_partner(self) -> bool:
        """Whether a bot can play player 2: in solo only (the player, or the bot, plays player 1)."""
        return self.player_count == 1

    @property
    def map_folder(self) -> str:
        """The folder of the maps: the ones for two players once a bot partner is added."""
        return "twoPlayer" if self.game_player_count > 1 else "onePlayer"

    def toggle_bot_partner(self) -> None:
        """Add a bot as player 2 (with its own character), or remove it."""
        if self.can_add_bot_partner:
            self.bot_partner.value = not self.bot_partner.value

    @property
    def can_choose_bot(self) -> bool:
        """Whether the bot can play the game: in solo only (any character and difficulty: it plays
        with the genome of the character, and reads the monsters of the map)."""
        return self.player_count == 1

    def toggle_bot(self) -> None:
        """Let the bot play the game, or the player again."""
        if self.can_choose_bot:
            self.bot.value = not self.bot.value

    def choose_character(self, player: int, step: int) -> None:
        """
        Choose the previous or next character of a player, wrapping around the list (the arrows of a row).
        In co-op, a player only changes their own character, and the party is told.

        Args:
            player (int): The index of the player of the row (0 for the first one).
            step (int): The number of characters to move, negative to go backwards.
        """
        if self.is_multiplayer and player != self.my_slot.value:
            return
        indices = list(self.character_indices.value)
        indices[player] = (indices[player] + step) % len(self.CHARACTERS)
        self.character_indices.value = tuple(indices)
        if self.is_multiplayer:
            IPartyService.instance().select_class(self.character_of(player))

    # --- the difficulty --------------------------------------------------------------

    @property
    def needs_custom_file(self) -> bool:
        """Whether the chosen difficulty requires a map file."""
        return self.difficulty.value is Difficulty.PERSONALIZED

    def choose_difficulty(self, difficulty: Difficulty) -> None:
        """
        Choose a difficulty (the buttons of the difficulties). In co-op, only the leader chooses it, and
        the party is told. The personalized one asks for a map file (the dialog runs in the background),
        and is only kept once a valid file is chosen: otherwise the previous difficulty comes back.

        Args:
            difficulty (Difficulty): The difficulty clicked.
        """
        if not self.is_leader.value:
            return
        if difficulty is Difficulty.PERSONALIZED:
            self._previous_difficulty = self.difficulty.value
        self.difficulty.value = difficulty
        if difficulty is Difficulty.PERSONALIZED:
            self._choose_file()
        elif self.is_multiplayer:
            IPartyService.instance().set_difficulty(difficulty.name)

    def _choose_file(self) -> None:
        if self.choosing_file.value:
            return
        self.choosing_file.value = True
        self.error.value = NO_MESSAGE
        current = self.custom_file.value
        start = None if current is None else current.parent
        self.tasks.run(lambda: FileDialogService.choose_json_file(start), self._on_file_chosen, self._on_dialog_failed)

    def _on_dialog_failed(self, error: Exception) -> None:
        """The dialog could not be opened: the screen is usable again. Any other error is a bug, raised again."""
        if not isinstance(error, (OSError, ValueError, subprocess.SubprocessError)):
            raise error
        logger.warning("file dialog failed: %s", error)
        self.choosing_file.value = False
        self.difficulty.value = self._previous_difficulty
        self.error.value = NewGameMessage(NewGameNotice.FILE_DIALOG_FAILED)

    def _on_file_chosen(self, path: Path | None) -> None:
        self.choosing_file.value = False
        if path is None:  # cancelled: the previous difficulty is back (the party was never told), the file is kept
            self.difficulty.value = self._previous_difficulty
            return
        try:
            map_data = self._read_map(path)
        except INVALID_MAP_ERRORS as error:
            logger.warning("invalid map file %s: %r", path, error)
            self.difficulty.value = self._previous_difficulty
            self.error.value = NewGameMessage(NewGameNotice.INVALID_MAP_FILE)
            return
        self.set_custom_file(path)
        if self.is_multiplayer:  # the guest has no file: it plays the map sent to the party
            IPartyService.instance().set_difficulty(Difficulty.PERSONALIZED.name, custom_map_data=map_data)

    def _read_map(self, path: Path) -> dict[str, Any]:
        """
        Read a map file and check that a game can be built from it, with all the players of the game.

        Args:
            path (Path): The map file.

        Returns:
            dict[str, Any]: The JSON of the map.

        Raises:
            Exception: One of INVALID_MAP_ERRORS if the file is unusable (not readable, not JSON, not a map...).
        """
        map_data = cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))
        GameManager.new_game(str(path), self.build_players())
        return map_data

    def set_custom_file(self, path: Path) -> None:
        """
        Remember the map file chosen for the personalized difficulty.

        Args:
            path (Path): The map file.
        """
        self.custom_file.value = path

    # --- the lobby (co-op) -------------------------------------------------------------

    def _follow_the_lobby(self) -> None:
        """Send the default character, show what the party chose, then follow the lobby."""
        service = IPartyService.instance()
        self._sync_members(service.party)
        service.select_class(self.character_of(self.my_slot.value))
        self._sync_party(service.party)
        self.tasks.watch(service.party_state, self._on_party_changed, now=False)
        self.tasks.watch(service.game_ready, self._on_game_ready, now=False)
        # A game already opened is joined at the first frame, not while the screen is being built.
        self.tasks.later(lambda: self._on_game_ready(service.game_ready_event))
        self.tasks.later(self._leave_if_alone)

    def _on_party_changed(self, party: dict[str, Any]) -> None:
        """The lobby changed the party: show it, and leave the screen if the other player is gone."""
        self._sync_party(party)
        self._leave_if_alone()

    def _leave_if_alone(self) -> None:
        """The party is no longer made of all the players of the screen (one left): back to the main menu."""
        if len(self.members.value) < self.player_count:
            self.back()

    def _sync_members(self, party: dict[str, Any]) -> None:
        me = IAuthService.instance().session.player
        members = tuple(str(member) for member in party.get("members", []))
        self.members.value = members
        self.my_slot.value = members.index(me) if me in members else 0
        self.is_leader.value = party.get("leader") == me

    def _sync_party(self, party: dict[str, Any]) -> None:
        """Show the choices of the party as the lobby gives them: the members, the classes, the difficulty."""
        self._sync_members(party)
        selected = party.get("selected_classes", {})
        indices = list(self.character_indices.value)
        for player, pseudo in enumerate(self.members.value[: self.player_count]):
            character = selected.get(pseudo)
            if character in self.CHARACTERS:
                indices[player] = self.CHARACTERS.index(character)
        self.character_indices.value = tuple(indices)
        difficulty = party.get("difficulty")
        if isinstance(difficulty, str) and difficulty in Difficulty.__members__:
            self.difficulty.value = Difficulty[difficulty]

    def _on_game_ready(self, ready_event: dict[str, Any] | None) -> None:
        """The game server opened the game: both players enter it."""
        if not ready_event:
            return
        IPartyService.instance().game_ready_event = None  # joined: no other screen joins it again
        self.enter_multiplayer_game(ready_event)

    def _on_launch_failed(self, error: Exception) -> None:
        """The game server could not open the game: the leader can try again. Any other error is a bug, raised again."""
        if not isinstance(error, (httpx.HTTPError, OSError)):
            raise error
        # The server says why it refused in the body of its answer, which str(error) does not include.
        reason = f" - {error.response.text}" if isinstance(error, httpx.HTTPStatusError) else ""
        logger.warning("could not create the room: %s%s", error, reason)
        self.launching.value = False
        self.error.value = NewGameMessage(NewGameNotice.CREATION_ERROR)

    def _message(self) -> NewGameMessage:
        if self.error.value.notice is not None:
            return self.error.value
        if self.is_multiplayer and not self.is_leader.value:
            return NewGameMessage(NewGameNotice.WAITING_FOR_LEADER)
        return NO_MESSAGE

    # --- the start of the game ---------------------------------------------------------

    def build_config(self) -> NewGameConfig:
        """
        Get the validated choices.

        Returns:
            NewGameConfig: The choices needed to start the game.

        Raises:
            ValueError: If the difficulty is personalized and no map file has been chosen.
        """
        if not self.can_start.value:
            raise ValueError("A personalized game needs a map file.")
        file = self.custom_file.value if self.needs_custom_file else None
        return NewGameConfig(self.characters, self.difficulty.value, file, self.bot.value, self.bot_partner.value)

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
        if not self.bot.value:
            return None
        name = game.board.players[0].name
        genome = Genome.for_duo_player(name, 0) if self.bot_partner.value else Genome.for_player(name)
        return BotDriver(BotPlayer(genome), game, turn=turn)

    def build_partner(self) -> BotPlayer:
        """The bot partner (player 2), with the finisher of the duo couple of its character (its solo genome while there is none)."""
        return LocalCoopGameManagerService.partner_for(self.characters[1])

    def build_players(self) -> list[AbcPlayer]:
        """Create the selected players with the default starting statistics."""
        return [PlayerFactory.create_default(character) for character in self.characters]

    def start(self) -> None:
        """
        Start the game: on this computer in solo (with the bots chosen), on the game server in co-op,
        where only the leader starts it (both players enter it when the lobby says it is ready).
        """
        if not self.can_start.value:
            return
        self.error.value = NO_MESSAGE
        if self.is_multiplayer:
            if not self.is_leader.value:
                self.error.value = NewGameMessage(NewGameNotice.ONLY_LEADER)
                return
            if self.launching.value:
                return
            self.launching.value = True
            self.tasks.run(IPartyService.instance().launch_game, lambda _room: None, self._on_launch_failed)
            return
        config = self.build_config()
        try:
            game = self._new_local_game(config)
        except INVALID_MAP_ERRORS as error:
            if config.custom_file is None:
                raise
            logger.warning("invalid map file %s: %r", config.custom_file, error)
            self.error.value = NewGameMessage(NewGameNotice.INVALID_MAP_FILE)
            return
        if self.navigation_manager is not None:
            # Imported here: the game screen leads back to this screen (play again).
            from ocd_app.views.GameView import GameView

            self.navigation_manager.goto(lambda screen, manager: GameView(screen, manager, game))

    def _new_local_game(self, config: NewGameConfig) -> IGameManagerService:
        """The game played on this computer, with the bots chosen."""
        map_path = str(self.resolve_map_path(config, self.map_folder))
        if config.bot_partner:
            coop = LocalCoopGameManagerService.start(
                map_path, self.build_players(), new_bot_game_id(), self.build_partner()
            )
            coop.bot_driver = self.build_bot_driver(coop.manager, coop.turn)
            return coop
        solo = LibGameManagerService.new_game(map_path, self.build_players(), new_game_id([]))
        solo.bot_driver = self.build_bot_driver(solo.manager)
        return solo

    def enter_multiplayer_game(self, ready_event: dict[str, Any]) -> None:
        """
        Open the game the game server opened for the party, from the same map on both computers:
        the map of the difficulty, or the personalized map sent with the event (the guest has no file).

        Args:
            ready_event (dict[str, Any]): The GAME_READY message of the lobby.

        Raises:
            ValueError: If a personalized game comes without its map.
        """
        if self.navigation_manager is None:
            return
        players = self.build_players()
        if self.difficulty.value is Difficulty.PERSONALIZED and self.custom_file.value is None:
            custom_map_data = ready_event.get("custom_map_data")
            if not isinstance(custom_map_data, dict):
                raise ValueError("A personalized multiplayer game needs map data.")
            map_data = cast(dict[str, Any], custom_map_data)
            initial_board = Board(GridLoader().load_data(map_data), players, 0)
            initial_board.createMap(0)
        else:
            map_path = self.resolve_map_path(self.build_config(), folder="twoPlayer")
            initial_board = GameManager.new_game(str(map_path), players).board
        RemoteGameLauncher.open(self.navigation_manager, ready_event, initial_board)

    @staticmethod
    def resolve_map_path(config: NewGameConfig, folder: str) -> Path:
        """
        The map file of a game: the personalized one, or the one of the difficulty.

        Args:
            config (NewGameConfig): The choices of the game.
            folder (str): The folder of the maps (onePlayer, twoPlayer).

        Returns:
            Path: The map file.
        """
        if config.custom_file is not None:
            return config.custom_file
        difficulty_dir = Path(str(files("ocd_lib") / "loaders" / "difficultyLevel"))
        if not difficulty_dir.exists():
            difficulty_dir = (
                Path(__file__).resolve().parents[4] / "ocd_lib" / "src" / "ocd_lib" / "loaders" / "difficultyLevel"
            )
        return difficulty_dir / folder / f"DifficultyMap{config.difficulty.value.title()}.json"

    def back(self) -> None:
        """Go back to the main menu, without keeping the choices."""
        if self.navigation_manager is None:
            return
        # Imported here: the home screen opens this screen.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
