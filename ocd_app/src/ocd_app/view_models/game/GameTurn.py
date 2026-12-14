"""The actions of a turn of the game screen, played on the game."""

from ctypes import ArgumentError

from ocd_app.services.AudioManager import AudioManager
from ocd_app.services.SoundEffect import SoundEffect
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.GameInfo import GameInfo
from ocd_app.view_models.game.GamePhase import GamePhase
from ocd_app.view_models.game.GameSession import GameSession
from ocd_app.view_models.PlayerViewModel import PlayerViewModel
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


class GameTurn:
    """
    The actions of a turn, played on the game with their sounds.

    Each action is only done in its state (roll the dice in StateRollDice, move in StatePlayer...);
    outside of it, it returns False and nothing happens.

    Methods:
        roll_dice, assign_dice, end_turn (self) -> bool:
            The actions of the turn, in their order.
        use_skill(self) -> bool:
            Roll the dice again with the skill of the player, before they are assigned.
        new_dice_assignment(self) -> DiceAssignmentViewModel:
            Start the assignment of the rolled dice, the one of the character of the player.
        move_player, attack_monster, on_grid_click:
            The actions on the grid during the turn of the player: a click on the player
            hides or shows the zones, a click on an attackable monster attacks it.
        rollback_last_action(self) -> bool:
            Cancel the last action.
        heal_player, upgrade_player_stat:
            Apply a reward of the end of level.
    """

    def __init__(
        self,
        context: GameContext,
        info: GameInfo,
        phase: GamePhase,
        session: GameSession,
        player_view_model: PlayerViewModel,
        audio: AudioManager,
    ) -> None:
        """
        Args:
            context (GameContext): The game seen by the screen.
            info (GameInfo): The monsters the player can attack, and the zones.
            phase (GamePhase): Whether the skill can be used.
            session (GameSession): The crash copy, written at each new turn.
            player_view_model (PlayerViewModel): The character of the player: its skill and its dice.
            audio (AudioManager): The sounds played by the actions.
        """
        self.context = context
        self.info = info
        self.phase = phase
        self.session = session
        self.player_view_model = player_view_model
        self.audio = audio

    def roll_dice(self) -> bool:
        """
        Roll player dice if currently in StateMonster (advancing to StateRollDice) or StateRollDice.
        In multiplayer, the new turn comes from the server later: the roll is sent right after it,
        the server plays both in their order (one click).
        """
        context, game_manager = self.context, self.context.game_manager
        if context.is_spectating:
            return False
        if context.is_state_active(StateMonster):
            game_manager.next()
            self.session.autosave()  # already written after the monsters, unless the game was loaded meanwhile
            if game_manager.is_multiplayer:
                game_manager.execute(RollDiceAction(context.player_index))
                self.audio.play(SoundEffect.DICE)
                return False
        if not context.is_state_active(StateRollDice):
            return False
        previous_state = game_manager.state()
        game_manager.execute(RollDiceAction(context.player_index))
        self.audio.play(SoundEffect.DICE)
        game_manager.next()
        return game_manager.state() is not previous_state

    def use_skill(self) -> bool:
        """
        Roll the dice again with the skill of the player, before they are assigned.

        Returns:
            bool: True if the dice were rolled again.
        """
        if not self.phase.can_use_skill or not self.player_view_model.reroll():
            return False
        self.audio.play(SoundEffect.DICE)
        return True

    def new_dice_assignment(self) -> DiceAssignmentViewModel:
        """
        Start the assignment of the rolled dice, the one of the character of the player.

        Returns:
            DiceAssignmentViewModel: No die is assigned yet.
        """
        return self.player_view_model.new_dice_assignment()

    def assign_dice(self, assignment: DiceAssignmentViewModel) -> bool:
        """
        Give the dice to the stats if currently in StateAssignDice: execute the actions of the assignment.

        Args:
            assignment (DiceAssignmentViewModel): The dice placed by the player.

        Returns:
            bool: True if the game went to the next state.
        """
        context, game_manager = self.context, self.context.game_manager
        if not context.is_state_active(StateAssignDice) or not assignment.is_complete:
            return False
        previous_state = game_manager.state()
        for action in assignment.actions(context.player_index):
            game_manager.execute(action)
        if not game_manager.is_multiplayer:
            game_manager.next()
            return game_manager.state() is not previous_state
        if context.player_index not in game_manager.assigned_players:
            game_manager.assigned_players.append(context.player_index)
        return True

    def end_turn(self) -> bool:
        """End the player's turn if currently in StatePlayer."""
        if not self.context.is_state_active(StatePlayer):
            return False
        # The monsters attack as soon as the game enters StateMonster, so during this transition.
        hp_before = self.context.player.hp
        changed = self.is_state_changed()
        if changed:
            self._play_monster_attack_sound(hp_before)
            # The monsters have played: the next turn starts from here, written in the crash copy.
            self.session.autosave()
        return changed

    def _play_monster_attack_sound(self, hp_before: int) -> None:
        """Play the hit sound if the player lost hp, the block sound if a monster attacked for nothing."""
        player, current_map = self.context.player, self.context.current_map
        if player.hp < hp_before:
            self.audio.play(SoundEffect.ATTACK)
            return
        players = current_map.players
        if player not in players:
            return
        # The monsters have moved: their attack is computed again where they stand now.
        attacks = MonsterManager().attaque(current_map)
        if attacks[players.index(player)] > 0:
            self.audio.play(SoundEffect.BLOCK)

    def is_state_changed(self) -> bool:
        """
        Go to the next state of the game.

        Returns:
            bool: True if the state changed.
        """
        game_manager = self.context.game_manager
        previous_state = game_manager.state()
        game_manager.next()
        return game_manager.state() is not previous_state

    def create_move_action(
        self, new_x: int, new_y: int, player_index: int | None = None
    ) -> MoveAction:
        """
        Create a MoveAction for the specified player and destination.

        Args:
            new_x (int): The column of the destination.
            new_y (int): The row of the destination.
            player_index (int | None): The player who moves, the player of the screen if None.

        Returns:
            MoveAction: The action, not executed.
        """
        index = self.context.player_index if player_index is None else player_index
        return MoveAction(index, new_x, new_y)

    def move_player(
        self, new_x: int, new_y: int, player_index: int | None = None
    ) -> bool:
        """
        Create and execute a MoveAction if in StatePlayer.

        Args:
            new_x (int): The column of the destination.
            new_y (int): The row of the destination.
            player_index (int | None): The player who moves, the player of the screen if None.

        Returns:
            bool: True if the player moved, False if the move is not allowed.
        """
        if not self.context.is_state_active(StatePlayer):
            return False
        action = self.create_move_action(new_x, new_y, player_index)
        try:
            self.context.game_manager.execute(action)
            self.audio.play(SoundEffect.MOVE)
            return True
        except (IActionError, ArgumentError):
            return False

    def create_attack_action(
        self, monster_index: int, player_index: int | None = None
    ) -> AttackAction:
        """
        Create an AttackAction for the specified player and target monster.

        Args:
            monster_index (int): The index of the attacked monster.
            player_index (int | None): The player who attacks, the player of the screen if None.

        Returns:
            AttackAction: The action, not executed.
        """
        index = self.context.player_index if player_index is None else player_index
        return AttackAction(index, monster_index)

    def attack_monster(
        self, monster_index: int, player_index: int | None = None
    ) -> bool:
        """
        Create and execute an AttackAction if in StatePlayer.

        Args:
            monster_index (int): The index of the attacked monster.
            player_index (int | None): The player who attacks, the player of the screen if None.

        Returns:
            bool: True if the attack was done, False if it is not allowed.
        """
        if not self.context.is_state_active(StatePlayer):
            return False
        action = self.create_attack_action(monster_index, player_index)
        try:
            self.context.game_manager.execute(action)
            self.audio.play(SoundEffect.ATTACK)
            return True
        except (IActionError, ArgumentError):
            return False

    def rollback_last_action(self) -> bool:
        """
        Reverse the last action performed in the game.

        Returns:
            bool: True if the rollback was successful, False otherwise.
        """
        try:
            self.context.game_manager.reverse(1)
            return True
        except (ArgumentError, TypeError):
            return False

    def on_grid_click(self, x: int, y: int) -> bool:
        """
        Handle a grid click during the turn of the player.

        A click on the player hides the zones (move and attack), a second one shows them again.
        A click on an attackable monster (in range, enough attack points) attacks it.
        Otherwise, a click moves the player.

        Args:
            x (int): The column of the clicked tile.
            y (int): The row of the clicked tile.

        Returns:
            bool: True if something changed (zones shown or hidden, attack or move).
        """
        context = self.context
        if not context.is_state_active(StatePlayer) or context.is_bot_game:
            return False
        if (x, y) == (context.player.posx, context.player.posy):
            self.info.toggle_zones()
            return True
        monster_index = self.info.get_monster_at(x, y)
        if monster_index is not None:
            if (x, y) not in self.info.attackable_monsters():
                return False  # the monster is not in the attack zone: nothing happens
            return self.attack_monster(monster_index)
        return self.move_player(x, y)

    def heal_player(self) -> None:
        """Execute the heal reward action in StateEndLvl and advance state."""
        self.context.game_manager.execute(RewardHpAction(self.context.player_index))
        self._reward_chosen()
        self.context.game_manager.next()

    def upgrade_player_stat(self, stats: tuple[int, int, int, int]) -> None:
        """
        Execute the base stat upgrade action in StateEndLvl and advance state.

        Args:
            stats (tuple[int, int, int, int]): What is added to move, attack, defense and range.
        """
        move, attack, defense, range_ = stats
        self.context.game_manager.execute(
            RewardStatAction(self.context.player_index, range=range_, attack=attack, defense=defense, move=move)
        )
        self._reward_chosen()
        self.context.game_manager.next()

    def _reward_chosen(self) -> None:
        """In multiplayer, the reward is chosen until the server says so: the popup is not opened again."""
        game_manager, player_index = self.context.game_manager, self.context.player_index
        if game_manager.is_multiplayer and player_index not in game_manager.rewarded_players:
            game_manager.rewarded_players.append(player_index)
