"""The commands of the game screen: its buttons, the map, and the states of the game server."""

from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.GameInfo import GameInfo
from ocd_app.view_models.game.GamePhase import GamePhase
from ocd_app.view_models.game.GamePopups import GamePopups
from ocd_app.view_models.game.GameScreen import GameScreen
from ocd_app.view_models.game.GameSession import GameSession
from ocd_app.view_models.game.GameTurn import GameTurn
from ocd_lib.state.StatePlayer import StatePlayer


class GameCommands:
    """
    What the buttons and the map call: each command plays the actions of the turn, publishes the
    result on the screen, and opens the end of the level or of the game if it came.

    Methods:
        roll, reroll, validate_dice, finish_turn, undo, click_tile (self, ...) -> None:
            The commands of the screen: its buttons and the map.
        on_network_update(self) -> None:
            Show a state sent by the game server (or by the bot partner).
        on_reward_chosen(self) -> None:
            Go on with the game once the reward of the end of the level is chosen.
    """

    def __init__(
        self,
        context: GameContext,
        info: GameInfo,
        phase: GamePhase,
        session: GameSession,
        turn: GameTurn,
        popups: GamePopups,
        screen: GameScreen,
    ) -> None:
        """
        Args:
            context (GameContext): The game seen by the screen.
            info (GameInfo): The dice of the player.
            phase (GamePhase): Whether the game is lost.
            session (GameSession): Leaving the game, and following the game server.
            turn (GameTurn): The actions of the turn.
            popups (GamePopups): The popups of the end of the level and of the game.
            screen (GameScreen): What the screen shows.
        """
        self.context = context
        self.info = info
        self.phase = phase
        self.session = session
        self.turn = turn
        self.popups = popups
        self.screen = screen

    def roll(self) -> None:
        """
        The Roll Dice button (or the bot): roll the dice, which roll on the screen before being placed.
        A dead solo player opens the end of the game instead.
        """
        if self.turn.roll_dice():
            self.screen.roll_on_screen()
        self.screen.refresh()
        if self.phase.is_game_over:
            self._end_if_over()

    def reroll(self) -> None:
        """
        The skill button (or the bot): roll the dice again with the skill, before they are assigned.
        In multiplayer, the new dice come from the server: they roll when they are received.
        """
        if self.turn.use_skill() and not self.context.game_manager.is_multiplayer:
            self.screen.roll_on_screen()
        self.screen.refresh()

    def validate_dice(self) -> None:
        """The Assign Dice button (or the bot): give the dice to the stats once they are all placed."""
        dice = self.screen.dice
        assignment = dice.assignment
        if assignment is None or not assignment.is_complete:
            return
        if self.turn.assign_dice(assignment):
            dice.set_assignment(None)
            self.screen.refresh()

    def finish_turn(self) -> None:
        """
        The End Turn button (or the bot): the monsters play. In multiplayer, the server makes them
        play: the button waits for its answer (on_network_update). Alone, the end of the level or
        of the game opens if it came.
        """
        if not self.context.is_state_active(StatePlayer):
            return
        if self.context.game_manager.is_multiplayer:
            self.turn.end_turn()
            self.screen.monster_turn = not self.context.is_bot_game
            self.screen.refresh()
            return
        if self.turn.end_turn():
            self.screen.refresh()
            self._end_if_over()

    def undo(self) -> None:
        """The undo button: cancel the last action of the player."""
        if self.turn.rollback_last_action():
            self.screen.refresh()

    def click_tile(self, column: int, row: int) -> None:
        """
        A click on a tile of the map, during the turn of the player: on the player, it hides or shows
        the zones; on a monster in the attack zone, it attacks it; elsewhere, the player moves there.

        Args:
            column (int): The column of the tile.
            row (int): The row of the tile.
        """
        if not self.popups.ending and self.turn.on_grid_click(column, row):
            self.screen.refresh()

    def on_network_update(self) -> None:
        """
        Show a state sent by the game server (or a move of the bot partner): the new dice of the
        player roll, the map follows the level, and the end of the level or of the game opens.
        Back to the main menu if the other player has left the game.
        """
        if self.popups.ending:
            return
        screen = self.screen
        screen.syncing.value = False
        screen.monster_turn = False  # the answer of the server: the buttons follow the game again
        if self.session.leave_if_ended():
            return
        changed, _level_changed = self.session.sync_network_state()
        if changed:
            dice = self.info.player_dice
            if dice != screen.last_rolled_dice and any(value > 0 for value in dice):
                screen.roll_on_screen()
            screen.last_rolled_dice = dice
        screen.refresh()  # without change, the connection was cut or is back: only the buttons change
        if changed:
            self._end_if_over()

    def on_reward_chosen(self) -> None:
        """
        The reward is chosen and its popup closed: the screen shows the next level (alone), or waits
        for the reward of the other player (multiplayer).
        """
        if self.session.leave_if_ended():  # the other player left while the popup was open
            return
        self.context.game_manager.consume_dirty()  # multiplayer: the states received while the popup was open
        self.context.follow_level()
        self.session.autosave()
        self.screen.last_rolled_dice = self.info.player_dice  # the dice of the next level are not rolled yet
        self.screen.refresh()

    def _end_if_over(self) -> None:
        """
        Once the game or the level is over, open its popup over the screen, which shows the last move
        behind it. Nothing can be played while it is open.
        """
        if self.popups.open_end_if_over():
            self.screen.refresh()
