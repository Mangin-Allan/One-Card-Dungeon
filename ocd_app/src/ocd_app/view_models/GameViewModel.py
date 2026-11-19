"""State and actions of the game screen, independent from pygame."""

from ctypes import ArgumentError
from dataclasses import dataclass
from pathlib import Path

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.AudioManager import AudioManager
from ocd_app.services.IGameManagerService import IGameManagerService
from ocd_app.services.SoundEffect import SoundEffect
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.playerType.Barbarian import Barbarian
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin


@dataclass(frozen=True)
class MonsterStat:
    """A monster statistic prepared for display."""

    name: str
    value: int
    icon_name: str


class GameViewModel:
    """
    The game seen by the game screen: the map, the monster, the player, and the actions of a turn.

    Each action is only done in its state (roll the dice in StateRollDice, move in StatePlayer...);
    outside of it, it returns False and nothing happens.

    Attributes:
        game_manager (IGameManagerService): The game.
        current_map (Map): The map of the current level.
        level (int): The index of the current level, from 0.
        monster (Monster): The monster shown in the monster panel.
        player (AbcPlayer): The player played on this screen.
        player_index (int): The index of this player in the map.
        audio (AudioManager): The sounds played by the actions.

    Methods:
        monster_name, monster_stats, player_stats, player_dice, grid_size (property):
            What the panels of the screen show.
        move_zone (property) -> frozenset[tuple[int, int]]:
            The tiles the player can move to now (empty while the zones are hidden).
        attack_zone (property) -> frozenset[tuple[int, int]]:
            The tiles of the monsters the player can attack (empty while the zones are hidden).
        is_game_over, is_end_level, is_won (property) -> bool:
            Whether the game or the level is over.
        open_victory(self) -> None:
            Open the victory popup.
        player_hp, player_base_stats (property):
            The hp and the stats without dice, for the end of level rewards.
        heal_player, upgrade_player_stat:
            Apply a reward of the end of level.
        is_state_active(self, state_type: type[AbcState]) -> bool:
            Whether the game is in a state.
        can_save (property) -> bool:
            Whether the game can be saved now.
        save_game(self, folder: Path) -> Path | None:
            Save the game.
        roll_dice, assign_dice, end_turn, end_turn_monster (self) -> bool:
            The actions of the turn, in their order.
        has_reroll_skill, can_use_skill, can_use_range_skill (property) -> bool:
            Whether the player has a skill rolling the dice again, and which skill can be used now.
        use_skill(self) -> bool:
            Roll the dice again with the skill of the player (witch, barbarian).
        move_player, attack_monster, on_grid_click:
            The actions on the grid during the turn of the player: a click on the player
            hides or shows the zones, a click on an attackable monster attacks it.
    """

    def __init__(
        self,
        game_manager: IGameManagerService,
        audio: AudioManager | None = None,
        navigation_manager: NavigationManager | None = None,
    ) -> None:
        """
        Prepare the state of the screen from the current map of the game.

        Args:
            game_manager (IGameManagerService): The game.
            audio (AudioManager | None): The sounds of the game (the shared manager if not given).
            navigation_manager (NavigationManager | None): Used to open the end of game popup (None in some tests).

        Raises:
            ValueError: If the game has no current map, or the map has no monster or no player.
        """
        self.game_manager = game_manager
        self.navigation_manager = navigation_manager
        self.audio = AudioManager.instance() if audio is None else audio
        game_map = game_manager.board().current_map
        level = game_manager.board().current_map_index
        if game_map is None or level is None:
            raise ValueError("A game view requires a current map.")

        self.current_map: Map = game_map
        self.level = level
        if not self.current_map.monsters:
            raise ValueError("A game view requires a map with a monster.")
        if not self.current_map.players:
            raise ValueError("A game view requires a map with a player.")

        self.monster = self.current_map.monsters[0]
        self.player = self.current_map.players[0]
        self.player_index = 0
        self.zones_hidden = False

    @property
    def monster_name(self) -> str:
        """The name of the monster, which is also the name of its image."""
        return self.monster.name

    @property
    def monster_stats(self) -> tuple[MonsterStat, ...]:
        """The stats of the monster, with the icon of each one."""
        return (
            MonsterStat("move", self.monster.move, "move"),
            MonsterStat("attack", self.monster.attack, "attack"),
            MonsterStat("defense", self.monster.defense, "defense"),
            MonsterStat("range", self.monster.range, "range"),
        )

    @property
    def player_stats(self) -> tuple[int, ...]:
        """The stats of the player for this turn (with the dice): move, attack, defense, range."""
        return (
            self.player.move_total,
            self.player.attack_total,
            self.player.defense_total,
            self.player.range_total,
        )

    @property
    def player_dice(self) -> tuple[int, int, int]:
        """The values of the three dice of the player."""
        return self.player.dices

    @property
    def grid_size(self) -> tuple[int, int]:
        """Return the grid size as (columns, rows)."""
        tiles = self.current_map.grid.tiles
        return len(tiles[0]), len(tiles)

    @property
    def is_game_over(self) -> bool:
        """Return whether the game has reached StateGameOver."""
        return self.is_state_active(StateGameOver)

    @property
    def move_zone(self) -> frozenset[tuple[int, int]]:
        """The tiles the player can move to now: during their turn, within their move points,
        unless the zones are hidden."""
        if not self.is_state_active(StatePlayer) or self.zones_hidden:
            return frozenset()
        return frozenset(VerifManager.reachable_tiles(self.player, self.current_map))

    @property
    def attack_zone(self) -> frozenset[tuple[int, int]]:
        """The tiles of the monsters the player can attack now (alive, in range and enough attack
        points for their defense), unless the zones are hidden."""
        if not self.is_state_active(StatePlayer) or self.zones_hidden:
            return frozenset()
        return self._attackable_monsters()

    def _attackable_monsters(self) -> frozenset[tuple[int, int]]:
        return frozenset(
            (monster.posx, monster.posy)
            for monster in self.current_map.monsters
            if monster.hp > 0
            and self.player.attack_total >= monster.defense
            and VerifManager.is_in_range(self.player, monster, self.current_map)
        )

    @property
    def is_end_level(self) -> bool:
        """Return whether the controller transitioned to StateEndLvl."""
        return self.is_state_active(StateEndLvl)

    @property
    def is_won(self) -> bool:
        """Return whether the last level is cleared (StateWin)."""
        return self.is_state_active(StateWin)

    def open_victory(self) -> None:
        """Open the victory popup over the screen, which becomes its darkened background."""
        if self.navigation_manager is None:
            return
        from ocd_app.views.EndGameView import EndGameView

        level = self.level
        self.navigation_manager.goto(lambda screen, manager: EndGameView(screen, manager, won=True, level=level))

    @property
    def player_hp(self) -> tuple[int, int]:
        """Return (current_hp, max_hp) of the player."""
        return self.player.hp, self.player.max_hp

    @property
    def player_base_stats(self) -> tuple[tuple[str, int, str], ...]:
        """Return the 4 base stats (key, value, icon_name) without dice bonuses."""
        return (
            ("move", self.player.move, "move"),
            ("attack", self.player.attack, "attack"),
            ("defense", self.player.defense, "defense"),
            ("range", self.player.range, "range"),
        )

    def heal_player(self) -> None:
        """Execute the heal reward action in StateEndLvl and advance state."""
        self.game_manager.execute(RewardHpAction(self.player_index))
        self.game_manager.next()

    def upgrade_player_stat(self, stats: tuple[int, int, int, int]) -> None:
        """
        Execute the base stat upgrade action in StateEndLvl and advance state.

        Args:
            stats (tuple[int, int, int, int]): What is added to move, attack, defense and range.
        """
        move, attack, defense, range_ = stats
        self.game_manager.execute(
            RewardStatAction(self.player_index, range=range_, attack=attack, defense=defense, move=move)
        )
        self.game_manager.next()

    def is_state_active(self, state_type: type[AbcState]) -> bool:
        """
        Return whether a state-specific action can currently be used.

        Args:
            state_type (type[AbcState]): The state to check.

        Returns:
            bool: True if the game is in this state.
        """
        return isinstance(self.game_manager.state(), state_type)

    @property
    def can_save(self) -> bool:
        """The game is saved between two turns only, before the dice are rolled."""
        return self.is_state_active(StateRollDice)

    def save_game(self, folder: Path) -> Path | None:
        """
        Save the game in the folder, in the file named after the game.

        The same game always goes to the same file: saving it again replaces its previous save.

        Args:
            folder (Path): The folder of the saves, created if it doesn't exist.

        Returns:
            Path | None: The save file, or None if the game can't be saved now (the dice are rolled).
        """
        if not self.can_save:
            return None
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{self.game_manager.game_id()}.json"
        self.game_manager.save(path)
        return path

    def roll_dice(self) -> bool:
        """Roll player dice if currently in StateRollDice."""
        if not self.is_state_active(StateRollDice):
            return False
        previous_state = self.game_manager.state()
        self.game_manager.execute(RollDiceAction(self.player_index))
        self.audio.play(SoundEffect.DICE)
        self.game_manager.next()
        return self.game_manager.state() is not previous_state

    @property
    def has_reroll_skill(self) -> bool:
        """Whether the skill of the player rolls the dice again (witch, barbarian)."""
        skill = self.player.skill(self.player_index)
        return skill is not None and not isinstance(skill, RangerAction)

    @property
    def can_use_skill(self) -> bool:
        """Whether the dice can be rolled again now with the skill: before they are assigned,
        once (per turn or level), and at exactly 1 HP for the barbarian."""
        return (
            self.is_state_active(StateAssignDice)
            and self.has_reroll_skill
            and self.player.skill_available
            and (not isinstance(self.player, Barbarian) or self.player.hp == 1)
        )

    @property
    def can_use_range_skill(self) -> bool:
        """Whether a die can go to the range instead of the move now (the ranger's skill, once per level)."""
        return (
            self.is_state_active(StateAssignDice)
            and isinstance(self.player.skill(self.player_index), RangerAction)
            and self.player.skill_available
        )

    def use_skill(self) -> bool:
        """
        Roll the dice again with the skill of the player, before they are assigned.

        Returns:
            bool: True if the dice were rolled again.
        """
        skill = self.player.skill(self.player_index)
        if not self.can_use_skill or skill is None:
            return False
        try:
            self.game_manager.execute(skill)
        except IActionError:
            return False
        self.audio.play(SoundEffect.DICE)
        return True

    def assign_dice(self, indices: tuple[int | None, int, int] = (0, 1, 2), range_die: int | None = None) -> bool:
        """
        Assign player dice if currently in StateAssignDice.

        Args:
            indices (tuple[int | None, int, int]): The index of the die given to move, attack and defense.
                The move is None when its die goes to the range.
            range_die (int | None): The die given to the range with the ranger's skill, None without it.

        Returns:
            bool: True if the game went to the next state.
        """
        if not self.is_state_active(StateAssignDice):
            return False
        if range_die is not None and not self.can_use_range_skill:
            return False
        assignment = AssignDiceAction(self.player_index, *indices)
        previous_state = self.game_manager.state()
        if range_die is not None:
            self.game_manager.execute(RangerAction(self.player_index, range_die))
        self.game_manager.execute(assignment)
        self.game_manager.next()
        return self.game_manager.state() is not previous_state

    def end_turn(self) -> bool:
        """End the player's turn if currently in StatePlayer."""
        if not self.is_state_active(StatePlayer):
            return False
        # The monsters attack as soon as the game enters StateMonster, so during this transition.
        hp_before = self.player.hp
        changed = self.is_state_changed()
        if changed:
            self._play_monster_attack_sound(hp_before)
        return changed

    def end_turn_monster(self) -> bool:
        """End the monster's turn if currently in StateMonster."""
        if not self.is_state_active(StateMonster):
            return False
        return self.is_state_changed()

    def _play_monster_attack_sound(self, hp_before: int) -> None:
        """Play the hit sound if the player lost hp, the block sound if a monster attacked for nothing."""
        if self.player.hp < hp_before:
            self.audio.play(SoundEffect.ATTACK)
            return
        players = self.current_map.players
        if self.player not in players:
            return
        # The monsters have moved: their attack is computed again where they stand now.
        attacks = MonsterManager().attaque(self.current_map)
        if attacks[players.index(self.player)] > 0:
            self.audio.play(SoundEffect.BLOCK)

    def is_state_changed(self) -> bool:
        """
        Go to the next state of the game.

        Returns:
            bool: True if the state changed.
        """
        previous_state = self.game_manager.state()
        self.game_manager.next()
        return self.game_manager.state() is not previous_state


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
        index = self.player_index if player_index is None else player_index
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
        if not self.is_state_active(StatePlayer):
            return False
        action = self.create_move_action(new_x, new_y, player_index)
        try:
            self.game_manager.execute(action)
            self.audio.play(SoundEffect.MOVE)
            return True
        except (IActionError, ArgumentError):
            return False

    def get_monster_at(self, x: int, y: int) -> int | None:
        """
        Return the index of a live monster at (x, y), or None if none found.

        Args:
            x (int): The column of the tile.
            y (int): The row of the tile.

        Returns:
            int | None: The index of the monster in the map.
        """
        for index, monster in enumerate(self.current_map.monsters):
            if monster.posx == x and monster.posy == y and monster.hp > 0:
                return index
        return None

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
        index = self.player_index if player_index is None else player_index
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
        if not self.is_state_active(StatePlayer):
            return False
        action = self.create_attack_action(monster_index, player_index)
        try:
            self.game_manager.execute(action)
            self.audio.play(SoundEffect.ATTACK)
            return True
        except (IActionError, ArgumentError):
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
        if not self.is_state_active(StatePlayer):
            return False
        if (x, y) == (self.player.posx, self.player.posy):
            self.zones_hidden = not self.zones_hidden
            return True
        monster_index = self.get_monster_at(x, y)
        if monster_index is not None:
            if (x, y) not in self._attackable_monsters():
                return False  # the monster is not in the attack zone: nothing happens
            return self.attack_monster(monster_index)
        return self.move_player(x, y)

    execute_move = move_player
    execute_attack = attack_monster
