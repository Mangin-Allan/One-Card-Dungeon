"""State and actions of the game screen, independent from pygame."""

from ctypes import ArgumentError
from dataclasses import dataclass
from enum import Enum

from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.AudioManager import AudioManager
from ocd_app.services.AutoSave import AutoSave
from ocd_app.services.SoundEffect import SoundEffect
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_app.shared.ISaveService import ISaveService
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.PlayerViewModel import PlayerViewModel
from ocd_app.view_models.PlayerViewModelFactory import PlayerViewModelFactory
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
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


class WaitingButtonStatus(Enum):
    """Semantic multiplayer status for the view's waiting indicator."""

    RECONNECTING = "reconnecting"
    SPECTATING = "spectating"
    WAITING_FOR_PARTNER = "waiting_for_partner"
    PARTNER_TURN = "partner_turn"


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
        player_view_model (PlayerViewModel): What the character of the player changes (skill, dice assignment).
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
        is_spectating (property) -> bool:
            Whether the player is dead in multiplayer: it watches the other one until the next level.
        should_open_end_level (property) -> bool:
            Whether the rewards popup is to be opened: the level is over and no reward is chosen yet.
        open_victory(self) -> None:
            Open the victory popup.
        player_hp, player_base_stats (property):
            The hp and the stats without dice, for the end of level rewards.
        heal_player, upgrade_player_stat:
            Apply a reward of the end of level.
        is_state_active(self, state_type: type[AbcState]) -> bool:
            Whether the game is in a state.
        shows_settings (property) -> bool:
            Whether the screen has the settings button (not for player 2 in multiplayer).
        can_save (property) -> bool:
            Whether the pause menu can be opened and the game saved now.
        save_game(self) -> bool:
            Save the game in the API.
        leave_if_ended(self) -> bool:
            Go back to the main menu if the other player has left the game.
        leave_cut_game(self) -> None, quit_game(self) -> None:
            Leave the game, keeping its crash copy (game cut) or deleting it (left without saving).
        autosave(self) -> None:
            Write the game in its crash copy if a new turn started.
        roll_dice, assign_dice, end_turn, end_turn_monster (self) -> bool:
            The actions of the turn, in their order.
        can_use_skill (property) -> bool, use_skill(self) -> bool:
            Roll the dice again with the skill of the player, before they are assigned.
        new_dice_assignment(self) -> DiceAssignmentViewModel:
            Start the assignment of the rolled dice, the one of the character of the player.
        move_player, attack_monster, on_grid_click:
            The actions on the grid during the turn of the player: a click on the player
            hides or shows the zones, a click on an attackable monster attacks it.
    """

    def __init__(
        self,
        game_manager: IGameManagerService,
        audio: AudioManager | None = None,
        navigation_manager: NavigationManager | None = None,
        save_service: ISaveService | None = None,
    ) -> None:
        """
        Prepare the state of the screen from the current map of the game.

        Args:
            game_manager (IGameManagerService): The game.
            audio (AudioManager | None): The sounds of the game (the shared manager if not given).
            navigation_manager (NavigationManager | None): Used to open the end of game popup (None in some tests).
            save_service (ISaveService | None): Where the game is saved (the shared service if not given).

        Raises:
            ValueError: If the game has no current map, or the map has no monster or no player.
        """
        self.game_manager = game_manager
        game_manager.consume_dirty()  # multiplayer: the states received meanwhile (in the pause menu)
        self.navigation_manager = navigation_manager
        self.save_service = ISaveService.instance() if save_service is None else save_service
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
        self.player_index = game_manager.player_index
        self.player = (
            self.current_map.players[self.player_index]
            if 0 <= self.player_index < len(self.current_map.players)
            else self.current_map.players[0]
        )
        self.player_view_model: PlayerViewModel = PlayerViewModelFactory.create(game_manager, self.player_index)
        self.zones_hidden = False
        # The player who saves the game keeps its crash copy (autosave), from screen to screen.
        if self.shows_settings and game_manager.auto_save is None:
            game_manager.auto_save = AutoSave(game_manager, self.save_service)
        self.autosave()

    @property
    def turn_number(self) -> int:
        """The current turn, starting at 1 and kept with the game across screens."""
        return self.game_manager.turn_number

    def _record_turn_start(self, previous_state: AbcState) -> None:
        """Count local transitions into the dice phase; multiplayer counts server state changes."""
        if (
            not self.game_manager.is_multiplayer
            and isinstance(self.game_manager.state(), StateRollDice)
            and not isinstance(previous_state, StateRollDice)
        ):
            self.game_manager.advance_turn_counter()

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
        """
        Return whether the game is lost: StateGameOver, or the solo player died.
        In multiplayer, a dead player watches the other one (is_spectating): the game is lost
        once every player is dead (StateGameOver).
        """
        if self.is_state_active(StateGameOver):
            return True
        return (
            not self.game_manager.is_multiplayer
            and self.is_state_active(StateMonster)
            and self.player.hp <= 0
        )

    @property
    def is_spectating(self) -> bool:
        """Whether the player is dead in multiplayer: it watches until the heal of the next level."""
        return self.game_manager.is_multiplayer and self.player.hp <= 0

    @property
    def move_zone(self) -> frozenset[tuple[int, int]]:
        """The tiles the player can move to now: during their turn, within their move points,
        unless the zones are hidden."""
        if not self.is_state_active(StatePlayer) or self.zones_hidden or not self.is_my_action_turn():
            return frozenset()
        return frozenset(VerifManager.reachable_tiles(self.player, self.current_map))

    @property
    def attack_zone(self) -> frozenset[tuple[int, int]]:
        """The tiles of the monsters the player can attack now (alive, in range and enough attack
        points for their defense), unless the zones are hidden."""
        if not self.is_state_active(StatePlayer) or self.zones_hidden or not self.is_my_action_turn():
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
    def should_open_end_level(self) -> bool:
        """
        Whether the rewards popup is to be opened: the level is over and the player has not chosen
        its reward yet. In multiplayer, the player who has chosen waits for the other one.
        """
        return self.is_end_level and self.player_index not in self.game_manager.rewarded_players

    @property
    def is_won(self) -> bool:
        """Return whether the last level is cleared (StateWin)."""
        return self.is_state_active(StateWin)

    def open_victory(self) -> None:
        """Open the victory popup over the screen, which becomes its darkened background."""
        if self.navigation_manager is None:
            return
        from ocd_app.views.EndGameView import EndGameView

        self._discard_crash_copy()
        level = self.level
        game_manager = self.game_manager
        self.navigation_manager.goto(
            lambda screen, manager: EndGameView(screen, manager, won=True, level=level, game_manager=game_manager)
        )

    def _discard_crash_copy(self) -> None:
        """The game is over: there is nothing left to go on with in its crash copy."""
        if self.game_manager.auto_save is not None:
            self.game_manager.auto_save.discard()

    def open_game_over(self) -> None:
        """Open the game over popup over the screen."""
        if self.navigation_manager is None:
            return
        from ocd_app.views.EndGameView import EndGameView

        self._discard_crash_copy()
        level = self.level
        game_manager = self.game_manager
        self.navigation_manager.goto(
            lambda screen, manager: EndGameView(
                screen, manager, won=False, level=level, game_manager=game_manager
            )
        )

    def open_end_level(self, return_view: ViewFactory) -> None:
        """Open the end of level rewards popup."""
        if self.navigation_manager is None:
            return
        from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel
        from ocd_app.views.EndLvlView import EndLevelView

        current_hp, max_hp = self.player_hp
        end_lvl_vm = EndLvlViewModel(
            current_hp=current_hp,
            max_hp=max_hp,
            base_stats=self.player_base_stats,
            on_heal=self.heal_player,
            on_upgrade_stat=self.upgrade_player_stat,
            bot_driver=self.game_manager.bot_driver,
        )
        self.navigation_manager.goto(
            lambda screen, manager: EndLevelView(
                screen=screen,
                navigation_manager=manager,
                view_model=end_lvl_vm,
                return_view=return_view,
            )
        )

    def open_pause_menu(self, resume_view: ViewFactory) -> None:
        """Open the pause popup."""
        if self.navigation_manager is None or not self.can_save:
            return
        from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel
        from ocd_app.views.PauseMenuView import PauseMenuView

        game_manager = self.game_manager
        pause_menu = PauseMenuViewModel(
            self.navigation_manager,
            on_save=self.save_game,
            resume_view=resume_view,
            on_exit=self.quit_game,
            has_ended=lambda: game_manager.has_ended,
            on_ended=self.leave_cut_game,
        )
        self.navigation_manager.goto(
            lambda screen, manager: PauseMenuView(screen, manager, pause_menu)
        )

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

    def is_my_action_turn(self) -> bool:
        """True si c'est au joueur local de se déplacer/attaquer (toujours True en solo)."""
        if not self.game_manager.is_multiplayer:
            return True
        return self.game_manager.active_player_index == self.player_index

    @property
    def my_dice_phase(self) -> str | None:
        """En multijoueur pendant la phase de dés : 'ROLL', 'ASSIGN' ou 'WAITING'."""
        gm = self.game_manager
        if not gm.is_multiplayer:
            return None
        if not (self.is_state_active(StateRollDice) or self.is_state_active(StateAssignDice)):
            return None
        if self.player_index not in gm.rolled_players:
            return "ROLL"
        if self.player_index not in gm.assigned_players:
            return "ASSIGN"
        return "WAITING"

    @property
    def partner(self) -> AbcPlayer | None:
        """Retourne l'entité du coéquipier en multijoueur, ou None en solo."""
        players = self.current_map.players
        if len(players) <= 1:
            return None
        partner_idx = 1 - self.player_index
        return players[partner_idx] if 0 <= partner_idx < len(players) else None

    @property
    def player_name(self) -> str | None:
        """
        Pseudo of the player of this screen: the one sent by the game server in multiplayer,
        the one of the logged account in solo.
        """
        pseudos = self.game_manager.player_pseudos
        if 0 <= self.player_index < len(pseudos):
            return pseudos[self.player_index]
        return IAuthService.instance().session.player or None

    @property
    def partner_name(self) -> str:
        """
        Pseudo of the partner, or the name of their class.

        The pseudos come from the game server, in player order: the party of the lobby can't be
        used, as it is made again (solo) when the lobby connection is cut during the game.
        """
        p = self.partner
        if p is None:
            return ""
        pseudos = self.game_manager.player_pseudos
        partner_idx = 1 - self.player_index
        if 0 <= partner_idx < len(pseudos):
            return pseudos[partner_idx]
        return str(getattr(p, "name", type(p).__name__))

    @property
    def can_roll_dice(self) -> bool:
        """Whether the player can currently roll the dice."""
        if self.is_spectating or self.is_bot_game or self.game_manager.is_reconnecting:
            return False
        phase = self.my_dice_phase
        if phase is not None:
            return phase == "ROLL"
        return self.is_state_active(StateRollDice) or self.is_state_active(StateMonster)

    @property
    def is_assign_dice_phase(self) -> bool:
        """Whether the player is currently in the dice assignment phase."""
        phase = self.my_dice_phase
        if phase is not None:
            return phase == "ASSIGN"
        return self.is_state_active(StateAssignDice)

    @property
    def can_end_turn(self) -> bool:
        """Whether the player can currently end their turn."""
        return (
            self.is_state_active(StatePlayer)
            and self.is_my_action_turn()
            and not self.is_bot_game
            and not self.game_manager.is_reconnecting
        )

    @property
    def waiting_button_state(self) -> tuple[bool, WaitingButtonStatus | None]:
        """Return whether the indicator is visible and its semantic status."""
        if self.game_manager.is_reconnecting:  # the connection is cut: nothing can be sent
            return True, WaitingButtonStatus.RECONNECTING
        if self.is_spectating and not self.is_end_level:
            return True, WaitingButtonStatus.SPECTATING
        if self.is_end_level and not self.should_open_end_level:
            return True, WaitingButtonStatus.WAITING_FOR_PARTNER
        phase = self.my_dice_phase

        if phase is not None:
            if phase == "WAITING" or (
                phase == "ASSIGN"
                and self.is_state_active(StateRollDice)
                and self.player_index in getattr(self.game_manager, "rolled_players", [])
            ):
                return True, WaitingButtonStatus.WAITING_FOR_PARTNER
            if self.is_state_active(StatePlayer) and not self.is_my_action_turn():
                return True, WaitingButtonStatus.PARTNER_TURN
            return False, None

        if self.is_state_active(StatePlayer) and not self.is_my_action_turn():
            return True, WaitingButtonStatus.PARTNER_TURN
        return False, None
    
    def sync_network_state(self) -> tuple[bool, bool]:
        """
        Synchronize state from network server in multiplayer if dirty.

        Returns:
            tuple[bool, bool]: (state_changed, level_changed)
        """
        gm = self.game_manager
        previous_state = gm.state()
        if not gm.consume_dirty():
            return False, False
        self._record_turn_start(previous_state)
        self.autosave()

        level_changed = False
        new_level = gm.board().current_map_index
        new_map = gm.board().current_map
        if new_level is not None and new_map is not None and new_level != self.level:
            self.level = new_level
            self.current_map = new_map
            if self.current_map.monsters:
                self.monster = self.current_map.monsters[0]
            if 0 <= self.player_index < len(self.current_map.players):
                self.player = self.current_map.players[self.player_index]
            level_changed = True
        return True, level_changed

    @property
    def partner_stats(self) -> tuple[tuple[str, int, str], ...]:
        """Les 4 stats totales du partenaire (clé, valeur, icône)."""
        p = self.partner
        if p is None:
            return ()
        return (
            ("move", p.move_total, "move"),
            ("attack", p.attack_total, "attack"),
            ("defense", p.defense_total, "defense"),
            ("range", p.range_total, "range"),
        )

    @property
    def partner_dice(self) -> tuple[int, int, int]:
        """Les 3 dés actuels du partenaire."""
        p = self.partner
        return p.dices if p is not None else (0, 0, 0)

    def heal_player(self) -> None:
        """Execute the heal reward action in StateEndLvl and advance state."""
        previous_state = self.game_manager.state()
        self.game_manager.execute(RewardHpAction(self.player_index))
        self._reward_chosen()
        self.game_manager.next()
        self._record_turn_start(previous_state)

    def _reward_chosen(self) -> None:
        """In multiplayer, the reward is chosen until the server says so: the popup is not opened again."""
        rewarded = self.game_manager.rewarded_players
        if self.game_manager.is_multiplayer and self.player_index not in rewarded:
            rewarded.append(self.player_index)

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
        self._reward_chosen()
        previous_state = self.game_manager.state()
        self.game_manager.next()
        self._record_turn_start(previous_state)

    def is_state_active(self, state_type: type[AbcState]) -> bool:
        """
        Return whether a state-specific action can currently be used.

        Args:
            state_type (type[AbcState]): The state to check.

        Returns:
            bool: True if the game is in this state.
        """
        return isinstance(self.game_manager.state(), state_type)

    def dice_assignment_of(self, action: AssignDiceAction, skill: IAction | None = None) -> DiceAssignmentViewModel:
        """
        The dice placed like the assignment chosen by the bot, to show them and play them.

        Args:
            action (AssignDiceAction): The assignment chosen by the bot.
            skill (IAction | None): The skill used with it: the ranger's die goes on the range. Default: None

        Returns:
            DiceAssignmentViewModel: The three dice in their slots.
        """
        assignment = self.new_dice_assignment()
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

    def leave_bot_game(self) -> None:
        """Stop watching the bot: back to the main menu (the game is not saved)."""
        if self.navigation_manager is None:
            return
        if self.game_manager.bot_driver is not None:
            self.game_manager.bot_driver.cancel()
        import pygame
        from ocd_app.view_models.BotEvents import BOT_STEP_READY
        pygame.time.set_timer(BOT_STEP_READY, 0)
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)

    @property
    def is_bot_game(self) -> bool:
        """Whether a bot plays this game while the player watches it."""
        return self.game_manager.bot_driver is not None

    @property
    def shows_settings(self) -> bool:
        """Only player 1 (who launched the game) pauses and saves it: a game has a single save.
        A game played by the bot is never saved."""
        return self.player_index == 0 and not self.is_bot_game

    @property
    def can_save(self) -> bool:
        """The game is paused and saved between two turns only: once the monsters have played
        (StateMonster, the Roll Dice button is waiting) or before the dice are rolled, while the
        player is alive; by player 1 only in multiplayer."""
        between_turns = self.is_state_active(StateRollDice) or (
            self.is_state_active(StateMonster) and not self.is_game_over
        )
        return self.shows_settings and between_turns

    def leave_if_ended(self) -> bool:
        """
        Go back to the main menu if the other player has left the game (multiplayer).

        Returns:
            bool: True if the game is over and the main menu is opened.
        """
        if not self.game_manager.has_ended or self.navigation_manager is None:
            return False
        from ocd_app.views.HomeView import HomeView

        self.leave_cut_game()
        self.navigation_manager.goto(HomeView)
        return True

    def leave_cut_game(self) -> None:
        """Leave a game cut by the other player or the network: its crash copy is kept, to go on later."""
        if self.game_manager.auto_save is not None:
            self.game_manager.auto_save.stop()
        self.game_manager.leave()

    def quit_game(self) -> None:
        """Leave the game without saving: its crash copy is deleted, its save is kept."""
        if self.game_manager.auto_save is not None:
            self.game_manager.auto_save.discard()
        self.game_manager.leave()

    def save_game(self) -> bool:
        """
        Save the game in the API, under the identifier of the game, and delete its crash copy.

        The same game always goes to the same save: saving it again replaces its previous save.
        A game loaded from a crash copy goes to the save the copy was made from.

        Returns:
            bool: True if saved, False if the game can't be saved now (the dice are rolled),
                the game server didn't give the game in time (multiplayer), or the API refused it.
        """
        if not self.can_save or self.game_manager.auto_save is None:
            return False
        return self.game_manager.auto_save.save()

    def roll_dice(self) -> bool:
        """
        Roll player dice if currently in StateMonster (advancing to StateRollDice) or StateRollDice.
        In multiplayer, the new turn comes from the server later: the roll is sent right after it,
        the server plays both in their order (one click).
        """
        if self.is_spectating:
            return False
        if self.is_state_active(StateMonster):
            previous_state = self.game_manager.state()
            self.game_manager.next()
            self._record_turn_start(previous_state)
            self.autosave()  # already written after the monsters, unless the game was loaded meanwhile
            if self.game_manager.is_multiplayer:
                self.game_manager.execute(RollDiceAction(self.player_index))
                self.audio.play(SoundEffect.DICE)
                return False
        if not self.is_state_active(StateRollDice):
            return False
        previous_state = self.game_manager.state()
        self.game_manager.execute(RollDiceAction(self.player_index))
        self.audio.play(SoundEffect.DICE)
        self.game_manager.next()
        return self.game_manager.state() is not previous_state

    @property
    def can_use_skill(self) -> bool:
        """Whether the dice can be rolled again now with the skill of the player, before they are assigned."""
        return self.is_state_active(StateAssignDice) and self.player_view_model.can_reroll

    def use_skill(self) -> bool:
        """
        Roll the dice again with the skill of the player, before they are assigned.

        Returns:
            bool: True if the dice were rolled again.
        """
        if not self.can_use_skill or not self.player_view_model.reroll():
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
        if not self.is_state_active(StateAssignDice) or not assignment.is_complete:
            return False
        previous_state = self.game_manager.state()
        for action in assignment.actions(self.player_index):
            self.game_manager.execute(action)
        if not self.game_manager.is_multiplayer:
            self.game_manager.next()
            return self.game_manager.state() is not previous_state
        if self.player_index not in self.game_manager.assigned_players:
            self.game_manager.assigned_players.append(self.player_index)
        return True

    def end_turn(self) -> bool:
        """End the player's turn if currently in StatePlayer."""
        if not self.is_state_active(StatePlayer):
            return False
        # The monsters attack as soon as the game enters StateMonster, so during this transition.
        hp_before = self.player.hp
        changed = self.is_state_changed()
        if changed:
            self._play_monster_attack_sound(hp_before)
            # The monsters have played: the next turn starts from here, written in the crash copy.
            self.autosave()
        return changed

    def end_turn_monster(self) -> bool:
        """End the monster's turn if currently in StateMonster: a new turn starts, autosaved."""
        if not self.is_state_active(StateMonster):
            return False
        changed = self.is_state_changed()
        self.autosave()
        return changed

    def autosave(self) -> None:
        """Write the game in its crash copy if a new turn started (player who saves only)."""
        if self.game_manager.auto_save is not None:
            self.game_manager.auto_save.new_turn()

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
        self._record_turn_start(previous_state)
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

    def rollback_last_action(self) -> bool:
        """
        Reverse the last action performed in the game.

        Returns:
            bool: True if the rollback was successful, False otherwise.
        """
        try:
            self.game_manager.reverse(1)
            return True
        except (ArgumentError, TypeError):
            return False

    def can_rollback_last_action(self) -> bool:
        return self.is_my_action_turn() and self.game_manager.can_reverse(self.player_index,1)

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
        if not self.is_state_active(StatePlayer) or self.is_bot_game:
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
