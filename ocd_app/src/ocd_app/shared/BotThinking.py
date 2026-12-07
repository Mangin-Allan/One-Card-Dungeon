"""The long decisions of a bot (its dice, its turn), computed in another process."""

from ocd_app.shared.AsyncTaskRunner import ProcessTask
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.GameManager import GameManager


class BotThinking:
    """
    The dice and the turn of a bot, computed in another process so the screen keeps running.
    The process gets a copy of the game without its change listeners (copy_for_simulation): on
    macOS and Windows the game is pickled to be sent, and the listeners of the screen can't be.

    Attributes:
        bot (BotPlayer): The bot that thinks.

    Methods:
        think_dice(self, game: GameManager) -> None:
            Start the dice choice, if it is not running.
        dice(self, game: GameManager) -> list[IAction] | None:
            The actions of the dice phase, once computed.
        turn(self, game: GameManager) -> list[IAction] | None:
            The moves and attacks of the turn, once computed.
        cancel(self) -> None:
            Stop the computations still running.
    """

    def __init__(self, bot: BotPlayer) -> None:
        """
        Create the thinking of a bot.

        Args:
            bot (BotPlayer): The bot that thinks.
        """
        self.bot = bot
        self._dice_task: ProcessTask[tuple[list[IAction], list[IAction]]] | None = None
        self._turn_task: ProcessTask[list[IAction]] | None = None

    def think_dice(self, game: GameManager) -> None:
        """
        Start the dice choice in the background, if it is not running: the longest decision,
        started as soon as the dice are rolled.

        Args:
            game (GameManager): The game, in the dice assignment state.
        """
        if self._dice_task is None:
            self._dice_task = ProcessTask(_choose_dice, self.bot, game.copy_for_simulation())

    def dice(self, game: GameManager) -> list[IAction] | None:
        """
        The actions of the dice phase (see BotPlayer.choose_dice), once computed; the turn planned
        with them is kept for turn. The computation starts if it is not running.

        Args:
            game (GameManager): The game, in the dice assignment state.

        Returns:
            list[IAction] | None: The actions, in their order (empty if none is allowed), None while thinking.

        Raises:
            RuntimeError: If the process failed.
        """
        self.think_dice(game)
        task = self._dice_task
        if task is None or not task.done:
            return None
        self._dice_task = None
        if task.error is not None:
            raise task.error
        if task.result is None:
            raise RuntimeError("The bot process returned no dice result.")
        actions, plan = task.result
        self.bot.remember_plan(plan, game)
        return actions

    def turn(self, game: GameManager) -> list[IAction] | None:
        """
        The moves and attacks of the turn (see BotPlayer.turn_plan: the turn planned with the dice
        if everyone still stands where they were), once computed. The computation starts if it is
        not running.

        Args:
            game (GameManager): The game, in the player state.

        Returns:
            list[IAction] | None: The actions to play, in order (maybe empty), None while thinking.

        Raises:
            RuntimeError: If the process failed.
        """
        if self._turn_task is None:
            self._turn_task = ProcessTask(_turn_plan, self.bot, game.copy_for_simulation())
        task = self._turn_task
        if not task.done:
            return None
        self._turn_task = None
        if task.error is not None:
            raise task.error
        # Le plan gardé avec les dés a servi dans le processus : il ne sert plus ici non plus
        self.bot.planned_turn = None
        return task.result or []

    def cancel(self) -> None:
        """Stop the computations still running: their results are never used."""
        for task in (self._dice_task, self._turn_task):
            if task is not None:
                task.cancel()
        self._dice_task = self._turn_task = None


def _choose_dice(bot: BotPlayer, game: GameManager) -> tuple[list[IAction], list[IAction]]:
    """Process entry point: the dice phase of the bot and the turn planned with it."""
    actions = bot.choose_dice(game)
    return actions, bot.planned_turn or []


def _turn_plan(bot: BotPlayer, game: GameManager) -> list[IAction]:
    """Process entry point: the turn of the bot (the one planned with its dice if still valid)."""
    return bot.turn_plan(game)
