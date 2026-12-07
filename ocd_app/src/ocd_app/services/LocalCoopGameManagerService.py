"""A local game for two players: the player (or a bot) and a bot partner, without any network."""

from collections.abc import Callable
from ctypes import ArgumentError

from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.shared.AsyncTaskRunner import ProcessTask
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.ai.BotPlayer import BotPlayer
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
    (play_partner_bot). The game is not saved: it is a game to watch the bots.

    Attributes:
        turn (CoopTurn): The order of the turns.
        partner (BotPlayer): The decisions of the bot partner (player 2).
        synced (bool): Always True: the game screen has nothing to wait for (see the remote game).

    Methods:
        start(cls, map_path: str, players: list[AbcPlayer], game_id: str, partner: BotPlayer) -> LocalCoopGameManagerService:
            Start a new game of two players.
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
        self._dice_task: ProcessTask[tuple[list[IAction], list[IAction]]] | None = None
        self._turn_task: ProcessTask[list[IAction]] | None = None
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

    # Les listes sont des copies : l'écran ajoute le joueur à son action (comme en réseau, où le
    # serveur renvoie ensuite les siennes). Ici, seul CoopTurn les tient à jour.

    @property
    def is_multiplayer(self) -> bool:
        return True

    @property
    def has_partner_bot(self) -> bool:
        return True

    @property
    def active_player_index(self) -> int:
        return self.turn.active_player

    @property
    def rolled_players(self) -> list[int]:
        return list(self.turn.rolled)

    @property
    def assigned_players(self) -> list[int]:
        return list(self.turn.assigned)

    @property
    def rewarded_players(self) -> list[int]:
        return list(self.turn.rewarded)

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
        for task in (self._dice_task, self._turn_task):
            if task is not None:
                task.cancel()
        self._dice_task = self._turn_task = None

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
        """Start the dice choice in the background, then play it (a roll again is chosen anew)."""
        if self._dice_task is None:
            self._dice_task = ProcessTask(_choose_dice, self.partner, self.manager.copy_for_simulation())
            return
        if not self._dice_task.done:
            return
        task, self._dice_task = self._dice_task, None
        if task.error is not None:
            raise task.error
        if task.result is None:
            raise RuntimeError("The bot process returned no dice result.")
        actions, plan = task.result
        self.partner.remember_plan(plan, self.manager)
        for action in actions:
            self.turn.execute(action)
        self._changed()

    def _play_partner_turn(self) -> None:
        """Plan the turn in the background, then play one action per step, then end the turn."""
        if self._partner_turn is None:
            if self._turn_task is None:
                self._turn_task = ProcessTask(_turn_plan, self.partner, self.manager.copy_for_simulation())
                return
            if not self._turn_task.done:
                return
            task, self._turn_task = self._turn_task, None
            if task.error is not None:
                raise task.error
            self._partner_turn = task.result or []
            self.partner.planned_turn = None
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


def _choose_dice(bot: BotPlayer, game: GameManager) -> tuple[list[IAction], list[IAction]]:
    """Process entry point: the dice phase of the partner and the turn planned with it."""
    actions = bot.choose_dice(game)
    return actions, bot.planned_turn or []


def _turn_plan(bot: BotPlayer, game: GameManager) -> list[IAction]:
    """Process entry point: the turn of the partner (the one planned with its dice if still valid)."""
    return bot.turn_plan(game)
