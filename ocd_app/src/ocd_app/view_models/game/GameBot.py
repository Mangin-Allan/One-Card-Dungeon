"""The bots of the game screen: the bot that plays the game, and the bot partner."""

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.ui.Observable import Observable, Readable, computed
from ocd_app.view_models.BotSpeed import BotSpeed
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.game.GameCommands import GameCommands
from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.GamePopups import GamePopups
from ocd_app.view_models.game.GameScreen import GameScreen
from ocd_app.view_models.game.GameTurn import GameTurn
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.interfaces.IAction import IAction


class GameBot:
    """
    The bots: they play like clicks of the player, at the ticks of their timer.

    Attributes:
        bot_paused (Observable[bool]): Whether the bot that plays the game is paused.
        bot_speed (Observable[BotSpeed]): How fast it plays.
        bot_delay (Readable[int]): The delay between two steps of the bots, 0 without any bot (or
            once the player has left the bot).

    Methods:
        on_bot_step(self) -> None, play_bot_step(self, step: BotStep) -> None:
            Let the bots play, at each tick of their timer.
        dice_assignment_of(self, action, skill) -> DiceAssignmentViewModel:
            The dice placed like the assignment chosen by the bot.
        toggle_bot_pause, toggle_bot_speed, leave_bot_game (self) -> None:
            The controls of a game played by the bot.
    """

    def __init__(
        self,
        context: GameContext,
        turn: GameTurn,
        popups: GamePopups,
        screen: GameScreen,
        commands: GameCommands,
        navigation_manager: NavigationManager | None,
    ) -> None:
        """
        Args:
            context (GameContext): The game seen by the screen, and its bots.
            turn (GameTurn): The moves and the attacks of the bot.
            popups (GamePopups): The bot chooses its reward in its popup, and waits under the others.
            screen (GameScreen): What the screen shows, and the dice rolling.
            commands (GameCommands): The buttons the bot presses.
            navigation_manager (NavigationManager | None): Used to leave the game (None in some tests).
        """
        self.context = context
        self.turn = turn
        self.popups = popups
        self.screen = screen
        self.commands = commands
        self.navigation_manager = navigation_manager
        game_manager = context.game_manager
        driver = game_manager.bot_driver
        self.bot_paused: Observable[bool] = Observable(driver is not None and driver.paused)
        self.bot_speed: Observable[BotSpeed] = Observable(BotSpeed.NORMAL if driver is None else driver.speed)
        self._bots_playing = Observable(driver is not None or game_manager.has_partner_bot)
        self.bot_delay: Readable[int] = computed(
            lambda: self.bot_speed.value.delay_ms if self._bots_playing.value else 0,
            self.bot_speed, self._bots_playing,
        )

    def on_bot_step(self) -> None:
        """
        A tick of the timer of the bots (on the thread of the game loop): the bot partner plays its
        next step (it comes back like a move of a remote player), then the bot of the player, once
        the dice have stopped rolling. In the rewards popup, the bot chooses its reward; nothing is
        played while the pause menu or the end of the game is open.
        """
        end_level = self.popups.end_level.value
        if end_level is not None:
            end_level.on_bot_step()
            return
        if self.popups.ending or self.popups.pause_menu.value is not None:
            return
        game_manager = self.context.game_manager
        game_manager.play_partner_bot()
        driver = game_manager.bot_driver
        if driver is None:
            return
        step = driver.update(driver.speed.delay_ms, ready=not self.screen.dice.rolling.value)
        if step is not None:
            self.play_bot_step(step)

    def play_bot_step(self, step: BotStep) -> None:
        """
        Play a step of the bot like a click of the player: same sounds, animations and popups.

        Args:
            step (BotStep): The step chosen by the bot.
        """
        action, commands = step.action, self.commands
        if step.kind is BotStepKind.ROLL:
            commands.roll()
        elif step.kind is BotStepKind.SKILL:
            commands.reroll()
        elif step.kind is BotStepKind.ASSIGN and isinstance(action, AssignDiceAction):
            self.screen.dice.set_assignment(self.dice_assignment_of(action, step.skill))
            commands.validate_dice()
        elif step.kind is BotStepKind.MOVE and isinstance(action, MoveAction):
            self._after_bot_action(self.turn.move_player(action.new_x, action.new_y))
        elif step.kind is BotStepKind.ATTACK and isinstance(action, AttackAction):
            self._after_bot_action(self.turn.attack_monster(action.monster))
        elif step.kind is BotStepKind.END_TURN:
            commands.finish_turn()

    def _after_bot_action(self, done: bool) -> None:
        """Show a move or an attack of the bot; a refused action ends its turn."""
        if done:
            self.screen.refresh()
            return
        driver = self.context.game_manager.bot_driver
        if driver is not None:
            driver.abandon_turn()

    def dice_assignment_of(self, action: AssignDiceAction, skill: IAction | None = None) -> DiceAssignmentViewModel:
        """
        The dice placed like the assignment chosen by the bot, to show them and play them.

        Args:
            action (AssignDiceAction): The assignment chosen by the bot.
            skill (IAction | None): The skill used with it: the ranger's die goes on the range. Default: None

        Returns:
            DiceAssignmentViewModel: The three dice in their slots.
        """
        assignment = self.turn.new_dice_assignment()
        if isinstance(skill, RangerAction):
            assignment.assign(skill.energy_dice_index, DiceSlot.RANGE)
        placed = (
            (action.move_dice_index, DiceSlot.MOVE),
            (action.attack_dice_index, DiceSlot.ATTACK),
            (action.defense_dice_index, DiceSlot.DEFENSE),
        )
        for die, slot in placed:
            if die is not None:  # pas de dé : la stat a été prise par une compétence (ranger)
                assignment.assign(die, slot)
        return assignment

    def toggle_bot_pause(self) -> None:
        """Pause or resume the bot that plays the game."""
        driver = self.context.game_manager.bot_driver
        if driver is not None:
            driver.toggle_pause()
            self.bot_paused.value = driver.paused

    def toggle_bot_speed(self) -> None:
        """Switch the bot that plays the game between its normal and its fast speed."""
        driver = self.context.game_manager.bot_driver
        if driver is not None:
            driver.toggle_speed()
            self.bot_speed.value = driver.speed

    def leave_bot_game(self) -> None:
        """Stop watching the bot: its clock and the computations of the bot partner stop, back to
        the main menu (the game is not saved)."""
        if self.navigation_manager is None:
            return
        game_manager = self.context.game_manager
        if game_manager.bot_driver is not None:
            game_manager.bot_driver.cancel()
        game_manager.leave()
        self._bots_playing.value = False  # bot_delay 0: the clock of the screen stops (BotTimer)
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
