"""Where the game screen is in the game, and what the player can do there."""

from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.model.WaitingButtonStatus import WaitingButtonStatus
from ocd_app.view_models.PlayerViewModel import PlayerViewModel
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin


class GamePhase:
    """
    Where the game is, and what the player can do now.

    Methods:
        is_game_over, is_end_level, is_won (property) -> bool:
            Whether the game or the level is over.
        should_open_end_level (property) -> bool:
            Whether the rewards popup is to be opened: the level is over and no reward is chosen yet.
        shows_settings (property) -> bool:
            Whether the screen has the settings button (not for player 2 in multiplayer).
        can_save (property) -> bool:
            Whether the pause menu can be opened and the game saved now.
        can_roll_dice, is_assign_dice_phase, can_end_turn, can_use_skill (property) -> bool:
            Whether the player can play the actions of the turn now.
        can_rollback_last_action(self) -> bool:
            Whether the last action of the player can be cancelled.
        waiting_button_state (property) -> tuple[bool, WaitingButtonStatus | None]:
            What the player waits for, if anything.
    """

    def __init__(self, context: GameContext, player_view_model: PlayerViewModel) -> None:
        """
        Args:
            context (GameContext): The game seen by the screen.
            player_view_model (PlayerViewModel): The character of the player, for its skill.
        """
        self.context = context
        self.player_view_model = player_view_model

    @property
    def is_game_over(self) -> bool:
        """
        Return whether the game is lost: StateGameOver, or the solo player died.
        In multiplayer, a dead player watches the other one (is_spectating): the game is lost
        once every player is dead (StateGameOver).
        """
        context = self.context
        if context.is_state_active(StateGameOver):
            return True
        return (
            not context.game_manager.is_multiplayer
            and context.is_state_active(StateMonster)
            and context.player.hp <= 0
        )

    @property
    def is_end_level(self) -> bool:
        """Return whether the controller transitioned to StateEndLvl."""
        return self.context.is_state_active(StateEndLvl)

    @property
    def should_open_end_level(self) -> bool:
        """
        Whether the rewards popup is to be opened: the level is over and the player has not chosen
        its reward yet. In multiplayer, the player who has chosen waits for the other one.
        """
        return self.is_end_level and self.context.player_index not in self.context.game_manager.rewarded_players

    @property
    def is_won(self) -> bool:
        """Return whether the last level is cleared (StateWin)."""
        return self.context.is_state_active(StateWin)

    @property
    def shows_settings(self) -> bool:
        """Only player 1 (who launched the game) pauses and saves it: a game has a single save.
        A game played by the bot is never saved."""
        return self.context.player_index == 0 and not self.context.is_bot_game

    @property
    def can_save(self) -> bool:
        """The game is paused and saved between two turns only: once the monsters have played
        (StateMonster, the Roll Dice button is waiting) or before the dice are rolled, while the
        player is alive; by player 1 only in multiplayer. With a bot partner, not while the player
        is dead: the game waits for the heal of the next level (or is lost with the bot)."""
        context = self.context
        between_turns = context.is_state_active(StateRollDice) or (
            context.is_state_active(StateMonster) and not self.is_game_over
        )
        dead_beside_its_bot = context.game_manager.has_partner_bot and context.player.hp <= 0
        return self.shows_settings and between_turns and not dead_beside_its_bot

    @property
    def can_roll_dice(self) -> bool:
        """Whether the player can currently roll the dice."""
        context = self.context
        if context.is_spectating or context.is_bot_game or context.game_manager.is_reconnecting:
            return False
        phase = context.my_dice_phase
        if phase is not None:
            return phase == "ROLL"
        return context.is_state_active(StateRollDice) or context.is_state_active(StateMonster)

    @property
    def is_assign_dice_phase(self) -> bool:
        """Whether the player is currently in the dice assignment phase."""
        phase = self.context.my_dice_phase
        if phase is not None:
            return phase == "ASSIGN"
        return self.context.is_state_active(StateAssignDice)

    @property
    def can_end_turn(self) -> bool:
        """Whether the player can currently end their turn."""
        context = self.context
        return (
            context.is_state_active(StatePlayer)
            and context.is_my_action_turn()
            and not context.is_bot_game
            and not context.game_manager.is_reconnecting
        )

    @property
    def can_use_skill(self) -> bool:
        """Whether the dice can be rolled again now with the skill of the player, before they are assigned."""
        return (
            self.context.is_state_active(StateAssignDice)
            and self.is_assign_dice_phase  # multiplayer: not once their dice are given
            and self.player_view_model.can_reroll
        )

    def can_rollback_last_action(self) -> bool:
        """Whether the last action of the player can be cancelled: during their own moves only."""
        context = self.context
        return context.is_my_action_turn() and context.game_manager.can_reverse(context.player_index, 1)

    @property
    def waiting_button_state(self) -> tuple[bool, WaitingButtonStatus | None]:
        """
        Return whether the indicator is visible and its semantic status. Never while the bot plays
        the game: everything goes on by itself, and its buttons (pause, speed, exit) take that place.
        """
        context = self.context
        if context.is_bot_game:
            return False, None
        if context.game_manager.is_reconnecting:  # the connection is cut: nothing can be sent
            return True, WaitingButtonStatus.RECONNECTING
        if context.is_spectating and not self.is_end_level:
            return True, WaitingButtonStatus.SPECTATING
        if self.is_end_level and not self.should_open_end_level:
            return True, WaitingButtonStatus.WAITING_FOR_PARTNER
        phase = context.my_dice_phase

        if phase is not None:
            if phase == "WAITING" or (
                phase == "ASSIGN"
                and context.is_state_active(StateRollDice)
                and context.player_index in getattr(context.game_manager, "rolled_players", [])
            ):
                return True, WaitingButtonStatus.WAITING_FOR_PARTNER
            if context.is_state_active(StatePlayer) and not context.is_my_action_turn():
                return True, WaitingButtonStatus.PARTNER_TURN
            return False, None

        if context.is_state_active(StatePlayer) and not context.is_my_action_turn():
            return True, WaitingButtonStatus.PARTNER_TURN
        return False, None
