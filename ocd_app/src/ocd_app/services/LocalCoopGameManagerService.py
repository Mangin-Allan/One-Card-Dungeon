"""A local game for two players: the player (or a bot) and a bot partner, without any network."""

from collections.abc import Callable
from ctypes import ArgumentError

from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.shared.BotThinking import BotThinking
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.managers.CoopTurn import CoopTurn
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


class LocalCoopGameManagerService(LibGameManagerService):
    """
    A game of two players on this computer: player 1 is the one of the screen (the player, or a bot
    with its BotDriver), player 2 is a bot partner.

    The game is seen by the screens like a multiplayer game: the turns follow the order of the game
    server (CoopTurn), and the partner plays like a remote player whose actions arrive one by one
    (consume_dirty, the callback of set_on_state_updated). The partner rolls and chooses its reward
    at once; its dice and its turn are computed in the background and played one step at a time
    (play_partner_bot). The game is saved like a solo game, under the name of a game with a bot
    (new_bot_game_id), so it is loaded again with its bot partner.

    Attributes:
        turn (CoopTurn): The order of the turns.
        partner (BotPlayer): The decisions of the bot partner (player 2).
        synced (bool): Always True: the game screen has nothing to wait for (see the remote game).

    Methods:
        start(cls, map_path: str, players: list[AbcPlayer], game_id: str, partner: BotPlayer) -> LocalCoopGameManagerService:
            Start a new game of two players.
        partner_for(character: str) -> BotPlayer:
            The bot partner of a character.
        from_save(cls, save_json: str, game_id: str, save_id: int | None, crash_id: int | None = None) -> LocalCoopGameManagerService:
            Open a saved game of the player with a bot partner.
        play_partner_bot(self) -> None:
            Play the next step of the bot partner, if it is its turn and its decision is ready.
    """

    synced = True

    def __init__(self, manager: GameManager, game_id: str, partner: BotPlayer) -> None:
        """
        Wrap a game of two players.

        Args:
            manager (GameManager): The game of the library, with two players.
            game_id (str): The identifier of the game.
            partner (BotPlayer): The bot that plays player 2.
        """
        super().__init__(manager, game_id)
        self.turn = CoopTurn(manager)
        self.partner = partner
        self._dirty = False
        self._on_state_updated: Callable[[], None] | None = None
        self._thinking = BotThinking(partner)
        self._partner_turn: list[IAction] | None = None

    @classmethod
    def start(
        cls, map_path: str, players: list[AbcPlayer], game_id: str, partner: BotPlayer
    ) -> "LocalCoopGameManagerService":
        """
        Start a new game of two players.

        Args:
            map_path (str): The JSON file of the maps (a difficulty level for two players).
            players (list[AbcPlayer]): The two players.
            game_id (str): The identifier of the game.
            partner (BotPlayer): The bot that plays player 2.

        Returns:
            LocalCoopGameManagerService: The new game.
        """
        return cls(GameManager.new_game(map_path, players), game_id, partner)

    @property
    def is_multiplayer(self) -> bool:
        return True

    @property
    def has_partner_bot(self) -> bool:
        return True

    @property
    def active_player_index(self) -> int:
        return self.turn.active_player

    @staticmethod
    def partner_for(character: str) -> BotPlayer:
        """
        The bot partner (player 2) of a character: the finisher of the duo couple of its class (its
        solo genome while there is none). The same bot at the start of a game and once it is loaded.

        Args:
            character (str): The name of the class of player 2 (Barbarian, Witch, Ranger, Paladin, PlayerBase).

        Returns:
            BotPlayer: The bot that plays player 2.
        """
        return BotPlayer(Genome.for_duo_player(character, 1), player=1)

    @classmethod
    def from_save(
        cls, save_json: str, game_id: str, save_id: int | None, crash_id: int | None = None
    ) -> "LocalCoopGameManagerService":
        """
        Open a saved game of the player with a bot partner: player 2 is played by the bot again
        (partner_for its character). The game was saved while the player was alive (see turn_save).

        Args:
            save_json (str): The JSON of the saved game.
            game_id (str): The identifier of the game, the name of the save.
            save_id (int | None): The save in the API, replaced when the game is saved again
                (None for the crash copy of a game never saved).
            crash_id (int | None): The crash copy the game was loaded from, which its autosave goes on writing.

        Returns:
            LocalCoopGameManagerService: The saved game, ready to be played again.

        Raises:
            ValueError: If the text is not valid JSON.
            TypeError: If the JSON is not a valid saved game.
            IndexError: If the saved game has no player 2.
        """
        manager = GameManager.from_save(save_json)
        game = cls(manager, game_id, cls.partner_for(manager.board.players[1].name))
        game.save_id = save_id
        game.crash_id = crash_id
        return game

    # Les listes sont des copies : l'écran ajoute le joueur à son action (comme en réseau, où le
    # serveur renvoie ensuite les siennes). Ici, seul CoopTurn les tient à jour.
    @property
    def rolled_players(self) -> list[int]:
        return list(self.turn.rolled)

    @property
    def assigned_players(self) -> list[int]:
        return list(self.turn.assigned)

    @property
    def rewarded_players(self) -> list[int]:
        return list(self.turn.rewarded)

    def turn_save(self) -> str | None:
        """
        The JSON of the game between two turns, for its crash copy: none while the player of the
        screen is dead, like its save (a dead player comes back with the heal of the next level).

        Returns:
            str | None: The game between two turns while the player of the screen is alive, else None.
        """
        if self.manager.board.players[self.player_index].hp <= 0:
            return None
        return super().turn_save()

    def execute(self, action: IAction) -> None:
        """
        Execute an action of the player of the screen, in the order of the turns.

        Args:
            action (IAction): The action.
        """
        self.turn.execute(action)
        self._changed()

    def next(self) -> None:
        """End the phase of the player of the screen (its turn, the monsters, the end of the level)."""
        self.turn.end_turn(self.player_index)
        self._changed()

    def consume_dirty(self) -> bool:
        """Return True once if the partner played since the last call."""
        dirty, self._dirty = self._dirty, False
        return dirty

    def set_on_state_updated(self, callback: Callable[[], None] | None) -> None:
        self._on_state_updated = callback

    def leave(self) -> None:
        """Stop the computations of the partner still running."""
        self._thinking.cancel()

    def play_partner_bot(self) -> None:
        """
        Play the next step of the partner: its dice once computed, then its moves and attacks one by
        one, then the end of its turn. Nothing while it waits for the player or is still thinking.
        """
        player = self.partner.player
        state = self.manager.state
        if not self.turn.waits_for(player):
            return
        if isinstance(state, StateAssignDice):
            self._play_partner_dice()
        elif isinstance(state, StatePlayer):
            self._play_partner_turn()

    def _play_partner_dice(self) -> None:
        """Choose the dice in the background, then play them (a roll again is chosen anew)."""
        actions = self._thinking.dice(self.manager)
        if actions is None:
            return
        for action in actions:
            self.turn.execute(action)
        self._changed()

    def _play_partner_turn(self) -> None:
        """Plan the turn in the background, then play one action per step, then end the turn."""
        if self._partner_turn is None:
            self._partner_turn = self._thinking.turn(self.manager)
            if self._partner_turn is None:
                return
        if self._partner_turn:
            try:
                self.turn.execute(self._partner_turn.pop(0))
            except (ArgumentError, IActionError):
                self._partner_turn = []  # une action refusée termine le tour
            self._changed()
            return
        self._partner_turn = None
        self.turn.end_turn(self.partner.player)
        self._changed()

    def _changed(self) -> None:
        """Play what the partner does at once, then tell the screen that the game changed."""
        while self._play_partner_at_once():
            pass
        self._dirty = True
        if self._on_state_updated is not None:
            self._on_state_updated()

    def _play_partner_at_once(self) -> bool:
        """
        Play an instant step of the partner: its roll, its reward, or the start of the next turn
        after the monsters when the player of the screen is dead (it can't roll any more).

        Returns:
            bool: True if the partner did something.
        """
        player = self.partner.player
        state = self.manager.state
        if isinstance(state, StateRollDice) and self.turn.waits_for(player):
            self.turn.execute(RollDiceAction(player))
            return True
        if isinstance(state, StateEndLvl) and self.turn.waits_for(player):
            self.turn.execute(self.partner.choose_reward(self.manager) or RewardHpAction(player))
            return True
        screen_player_dead = self.manager.board.players[self.player_index].hp <= 0
        if isinstance(state, StateMonster) and screen_player_dead and player in self.turn.alive_players():
            self.turn.end_turn(player)
            return True
        return False

