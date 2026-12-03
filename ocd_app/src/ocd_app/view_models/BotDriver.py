"""The bot that plays the game while the player watches it, independent from pygame."""

from ocd_app.shared.AsyncTaskRunner import ProcessTask
from ocd_app.view_models.BotSpeed import BotSpeed
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.CoopTurn import CoopTurn
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


class BotDriver:
    """
    Plays the game for the player, one step at a time, with a delay between two steps.
    It only decides: the screens play each step like a click of the player (sounds, animations,
    end of level and end of game included). It is kept with the game from screen to screen.

    Attributes:
        bot (BotPlayer): The decisions of the bot.
        game (GameManager): The game of the library, read by the bot.
        speed (BotSpeed): The delay between two steps.
        paused (bool): Whether the bot waits for the player to resume it.
        turn (CoopTurn | None): The order of the turns of a game with a bot partner, None alone: the
            bot then waits for its roll, its assignment and its turn.

    Methods:
        toggle_pause(self) -> None:
            Pause or resume the bot.
        toggle_speed(self) -> None:
            Switch between the normal and the fast speed.
        update(self, dt_ms: int, ready: bool = True) -> BotStep | None:
            The step to play now, if its delay is over.
        abandon_turn(self) -> None:
            Forget the rest of the turn: the next step ends it.
    """

    def __init__(
        self,
        bot: BotPlayer,
        game: GameManager,
        speed: BotSpeed = BotSpeed.NORMAL,
        turn: CoopTurn | None = None,
    ) -> None:
        """
        Create the driver of a game played by a bot.

        Args:
            bot (BotPlayer): The decisions of the bot.
            game (GameManager): The game of the library, read by the bot.
            speed (BotSpeed): The delay between two steps. Default: BotSpeed.NORMAL
            turn (CoopTurn | None): The order of the turns, with a bot partner. Default: None
        """
        self.bot = bot
        self.game = game
        self.speed = speed
        self.turn = turn
        self.paused = False
        self._elapsed_ms = 0
        self._dice_task: ProcessTask[tuple[list[IAction], list[IAction]]] | None = None
        self._turn_task: ProcessTask[list[IAction]] | None = None
        self._turn: list[IAction] | None = None

    def toggle_pause(self) -> None:
        """Pause or resume the bot."""
        self.paused = not self.paused

    def toggle_speed(self) -> None:
        """Switch between the normal and the fast speed."""
        self.speed = BotSpeed.FAST if self.speed is BotSpeed.NORMAL else BotSpeed.NORMAL

    def abandon_turn(self) -> None:
        """Forget the rest of the turn (an action was refused): the next step ends the turn."""
        self._turn = []

    def cancel(self) -> None:
        """Stop publishing a pending background dice computation."""
        if self._dice_task is not None:
            self._dice_task.cancel()
            self._dice_task = None
        if self._turn_task is not None:
            self._turn_task.cancel()
            self._turn_task = None

    def update(self, dt_ms: int, ready: bool = True) -> BotStep | None:
        """
        The step to play now: once the delay of the speed is over, while not paused and while the
        screen is ready (no dice rolling). The dice choice, the longest one, is computed in the
        background as soon as the dice are rolled.

        Args:
            dt_ms (int): The time since the last update, in milliseconds.
            ready (bool): Whether the screen can play a step now. Default: True

        Returns:
            BotStep | None: The step to play, None if it is not the time yet.

        Raises:
            RuntimeError: If the bot found no dice assignment.
        """
        state = self.game.state
        if isinstance(state, StateAssignDice) and self._dice_task is None and self._my_part():
            game, bot = self.game, self.bot
            self._dice_task = ProcessTask(_choose_dice, bot, game.copy_for_simulation())
        if self.paused or not ready:
            return None
        self._elapsed_ms += dt_ms
        if self._elapsed_ms < self.speed.delay_ms:
            return None
        step = self._next_step()
        if step is not None:
            self._elapsed_ms = 0
        return step

    def _my_part(self) -> bool:
        """
        Whether the bot has something to do now: always alone; with a partner, its roll, its assignment
        or its turn (after the monsters, it starts the next turn like the player would).
        """
        if self.turn is None or isinstance(self.game.state, StateMonster):
            return True
        return self.turn.waits_for(self.bot.player)

    def _next_step(self) -> BotStep | None:
        """The step of the current state, None while the bot is still thinking."""
        state = self.game.state
        if not self._my_part():
            return None
        if isinstance(state, (StateRollDice, StateMonster)):
            return BotStep(BotStepKind.ROLL)
        if isinstance(state, StateAssignDice):
            return self._dice_step()
        if isinstance(state, StatePlayer):
            if self._turn is None:
                if self._turn_task is None:
                    self._turn_task = ProcessTask(_plan_turn, self.bot, self.game.copy_for_simulation())
                    return None
                if not self._turn_task.done:
                    return None
                if self._turn_task.error is not None:
                    raise self._turn_task.error
                self._turn = self._turn_task.result or []
                self._turn_task = None
            if not self._turn:
                self._turn = None
                return BotStep(BotStepKind.END_TURN)
            action = self._turn.pop(0)
            if isinstance(action, MoveAction):
                kind = BotStepKind.MOVE
            elif isinstance(action, AttackAction):
                kind = BotStepKind.ATTACK
            else:
                raise TypeError(f"Unsupported bot action: {type(action).__name__}")
            return BotStep(kind, action)
        if isinstance(state, StateEndLvl):
            return BotStep(BotStepKind.REWARD, self.bot.choose_reward(self.game))
        return None

    def _dice_step(self) -> BotStep | None:
        """
        The dice phase, once the background choice is done: the dice rolled again by the skill
        (the new dice are chosen next), or their assignment with the skill used with it (the ranger).
        """
        task = self._dice_task
        if task is None or not task.done:
            return None
        self._dice_task = None
        if task.error is not None:
            raise task.error
        result = task.result
        if result is None:
            raise RuntimeError("The bot process returned no dice result.")
        actions, plan = result
        self.bot.remember_plan(plan, self.game)
        if not actions:
            raise RuntimeError("The bot found no dice assignment.")
        if isinstance(actions[-1], ISkillAction):
            return BotStep(BotStepKind.SKILL, actions[-1])
        skill = actions[0] if len(actions) > 1 else None
        return BotStep(BotStepKind.ASSIGN, actions[-1], skill)


def _choose_dice(bot: BotPlayer, game: GameManager) -> tuple[list[IAction], list[IAction]]:
    """Process entry point for the expensive dice planning."""
    actions = bot.choose_dice(game)
    return actions, bot.planned_turn or []


def _plan_turn(bot: BotPlayer, game: GameManager) -> list[IAction]:
    """Process entry point for the expensive turn planning."""
    return bot.planner.plan_turn(game, bot.player)
