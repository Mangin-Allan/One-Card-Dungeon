"""The bot that plays the game while the player watches it, independent from pygame."""

from ocd_app.shared.BotThinking import BotThinking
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
        self._thinking = BotThinking(bot)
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
        """Stop the computations of the bot still running."""
        self._thinking.cancel()

    def update(self, dt_ms: int, ready: bool = True) -> BotStep | None:
        """
        The step to play now: once the delay of the speed is over, while not paused and while the
        screen is ready (no dice rolling). The reward of the end of a level is chosen even while
        paused: its popup hides the button that resumes the bot. The dice choice, the longest one,
        is computed in the background as soon as the dice are rolled.

        Args:
            dt_ms (int): The time since the last update, in milliseconds.
            ready (bool): Whether the screen can play a step now. Default: True

        Returns:
            BotStep | None: The step to play, None if it is not the time yet.

        Raises:
            RuntimeError: If the bot found no dice assignment.
        """
        state = self.game.state
        if isinstance(state, StateAssignDice) and self._my_part():
            self._thinking.think_dice(self.game)
        if not ready or (self.paused and not isinstance(state, StateEndLvl)):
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
                self._turn = self._thinking.turn(self.game)
                if self._turn is None:
                    return None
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
        actions = self._thinking.dice(self.game)
        if actions is None:
            return None
        if not actions:
            raise RuntimeError("The bot found no dice assignment.")
        if isinstance(actions[-1], ISkillAction):
            return BotStep(BotStepKind.SKILL, actions[-1])
        skill = actions[0] if len(actions) > 1 else None
        return BotStep(BotStepKind.ASSIGN, actions[-1], skill)

