"""State and actions of the game screen, independent from pygame."""

from ctypes import ArgumentError

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.AudioManager import AudioManager
from ocd_app.services.AutoSave import AutoSave
from ocd_app.services.SoundEffect import SoundEffect
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_app.shared.ISaveService import ISaveService
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Observable import Observable, Readable, computed
from ocd_app.view_models.BotSpeed import BotSpeed
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.DiceTrayViewModel import DiceTrayViewModel
from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel
from ocd_app.view_models.game.BoardInfo import BoardInfo
from ocd_app.view_models.game.GameControls import GameControls
from ocd_app.view_models.game.MonsterInfo import MonsterInfo
from ocd_app.view_models.game.PartnerInfo import PartnerInfo
from ocd_app.view_models.game.PlayerInfo import PlayerInfo
from ocd_app.view_models.game.Stats import Stats
from ocd_app.view_models.game.WaitingButtonStatus import WaitingButtonStatus
from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel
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


class GameViewModel:
    """
    The game seen by the game screen: the map, the monster, the player, and the actions of a turn.

    Each action is only done in its state (roll the dice in StateRollDice, move in StatePlayer...);
    outside of it, it returns False and nothing happens.

    The screen follows observables: after each change of the game (a click, a step of a bot, a
    state sent by the game server), ``refresh`` publishes what the screen shows, and only the
    parts that changed are redrawn. The buttons and the map call the commands of the screen
    (``roll``, ``validate_dice``, ``finish_turn``, ``click_tile``...), which play the actions of
    the turn and publish the result. The pause menu and the rewards of the end of the level have
    their own view model, published in ``pause_menu`` and ``end_level``: the screen shows them over
    the game, which stays behind. Once the game is over, its popup opens at the next frame, over
    the screen drawn with the last move.

    Attributes:
        game_manager (IGameManagerService): The game.
        current_map (Map): The map of the current level.
        level (int): The index of the current level, from 0.
        monster (Monster): The monster shown in the monster panel.
        player (AbcPlayer): The player played on this screen.
        player_index (int): The index of this player in the map.
        player_view_model (PlayerViewModel): What the character of the player changes (skill, dice assignment).
        audio (AudioManager): The sounds played by the actions.
        tasks (Tasks): What the screen waits for (the states of the game server, the popups), cancelled
            when the screen goes away.
        dice (DiceTrayViewModel): The dice of the player: their roll, and where they are placed.
        board_info, monster_info, player_info, partner_info, controls (Observable): What the map,
            the panels and the buttons show (see view_models/game).
        syncing (Observable[bool]): Whether the screen waits for the first state of the game server.
        bot_paused (Observable[bool]): Whether the bot that plays the game is paused.
        bot_speed (Observable[BotSpeed]): How fast it plays.
        bot_delay (Readable[int]): The delay between two steps of the bots, 0 without any bot (or
            once the player has left the bot).
        can_validate_dice, can_place_dice, can_reroll (Readable[bool]): Whether the dice, placed,
            can be given to the stats, whether they can be placed, and whether the skill can roll
            them again now (never while they roll).
        pause_menu (Observable[PauseMenuViewModel | None]): The open pause menu.
        end_level (Observable[EndLvlViewModel | None]): The open rewards popup of the end of the level.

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
        open_end_level(self) -> None:
            Open the rewards popup of the end of the level.
        open_pause_menu(self) -> None:
            Open the pause menu, between two turns only.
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
        refresh(self) -> None:
            Publish the game as it is now.
        roll, reroll, validate_dice, finish_turn, undo, click_tile, pause (self, ...) -> None:
            The commands of the screen: its buttons and the map.
        on_network_update(self) -> None:
            Show a state sent by the game server (or by the bot partner).
        on_bot_step(self) -> None, play_bot_step(self, step: BotStep) -> None:
            Let the bots play, at each tick of their timer.
        toggle_bot_pause, toggle_bot_speed, leave_bot_game (self) -> None:
            The controls of a game played by the bot.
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
        game_manager.consume_dirty()  # multiplayer: the states received before the screen (the map is read below)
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

        self.tasks = Tasks()
        self.dice = DiceTrayViewModel()
        self._last_rolled_dice: tuple[int, ...] = self.player_dice  # the dice seen: a new roll is shown rolling
        self._monster_turn = False  # multiplayer: the turn is ended, the server makes the monsters play
        self._ending = False  # the popup of the end of the game or of the level opens at the next frame
        self._sync_dice()
        self.board_info: Observable[BoardInfo] = Observable(self._board_info())
        self.monster_info: Observable[MonsterInfo] = Observable(self._monster_info())
        self.player_info: Observable[PlayerInfo] = Observable(self._player_info())
        self.partner_info: Observable[PartnerInfo | None] = Observable(self._partner_info())
        self.controls: Observable[GameControls] = Observable(self._controls())
        self.syncing: Observable[bool] = Observable(game_manager.is_multiplayer and not game_manager.synced)
        self.pause_menu: Observable[PauseMenuViewModel | None] = Observable(None)
        self.end_level: Observable[EndLvlViewModel | None] = Observable(None)

        driver = game_manager.bot_driver
        self.bot_paused: Observable[bool] = Observable(driver is not None and driver.paused)
        self.bot_speed: Observable[BotSpeed] = Observable(BotSpeed.NORMAL if driver is None else driver.speed)
        self._bots_playing = Observable(driver is not None or game_manager.has_partner_bot)
        self.bot_delay: Readable[int] = computed(
            lambda: self.bot_speed.value.delay_ms if self._bots_playing.value else 0,
            self.bot_speed, self._bots_playing,
        )

        self.can_validate_dice: Readable[bool] = computed(
            lambda: self.controls.value.assigning and not self.dice.rolling.value and self.dice.complete.value,
            self.controls, self.dice.rolling, self.dice.complete,
        )
        self.can_place_dice: Readable[bool] = computed(
            lambda: self.controls.value.assigning and not self.dice.rolling.value,
            self.controls, self.dice.rolling,
        )
        self.can_reroll: Readable[bool] = computed(
            lambda: self.controls.value.can_use_skill and not self.dice.rolling.value,
            self.controls, self.dice.rolling,
        )
        # The states of the game server (or the moves of the bot partner) may come from another
        # thread: they are shown at the next frame, on the thread of the game loop.
        game_manager.set_on_state_updated(lambda: self.tasks.later(self.on_network_update))

    @property
    def turn_number(self) -> int:
        """The current turn, starting at 1 and kept with the game across screens."""
        return self.game_manager.board().turn_number

    @property
    def monster_name(self) -> str:
        """The name of the monster, which is also the name of its image."""
        return self.monster.name

    @property
    def monster_stats(self) -> Stats:
        """The stats of the monster."""
        return Stats(self.monster.move, self.monster.attack, self.monster.defense, self.monster.range)

    @property
    def player_stats(self) -> Stats:
        """The stats of the player for this turn, with the dice."""
        return Stats(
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

    def open_end_level(self) -> None:
        """Open the end of level rewards popup over the screen: it closes once the reward is chosen."""
        current_hp, max_hp = self.player_hp
        self.end_level.value = EndLvlViewModel(
            current_hp=current_hp,
            max_hp=max_hp,
            base_stats=self.player_base_stats,
            on_heal=self.heal_player,
            on_upgrade_stat=self.upgrade_player_stat,
            bot_driver=self.game_manager.bot_driver,
            on_chosen=self._on_reward_chosen,
        )

    def _on_reward_chosen(self) -> None:
        """
        The reward is chosen: the popup closes and the screen shows the next level (alone), or waits
        for the reward of the other player (multiplayer).
        """
        self.end_level.value = None
        self._ending = False
        if self.leave_if_ended():  # the other player left while the popup was open
            return
        self.game_manager.consume_dirty()  # multiplayer: the states received while the popup was open
        self._follow_level()
        self.autosave()
        self._last_rolled_dice = self.player_dice  # the dice of the next level are not rolled yet
        self.refresh()

    def open_pause_menu(self) -> None:
        """Open the pause menu over the screen, between two turns only: Resume closes it."""
        if self.navigation_manager is None or self._ending or not self.can_save:
            return
        game_manager = self.game_manager
        self.pause_menu.value = PauseMenuViewModel(
            self.navigation_manager,
            on_save=self.save_game,
            on_resume=self._close_pause_menu,
            on_exit=self.quit_game,
            has_ended=lambda: game_manager.has_ended,
            on_ended=self.leave_cut_game,
        )

    def _close_pause_menu(self) -> None:
        self.pause_menu.value = None

    @property
    def player_hp(self) -> tuple[int, int]:
        """Return (current_hp, max_hp) of the player."""
        return self.player.hp, self.player.max_hp

    @property
    def player_base_stats(self) -> tuple[tuple[str, int], ...]:
        """Return the 4 base stats (key, value) without dice bonuses."""
        return (
            ("move", self.player.move),
            ("attack", self.player.attack),
            ("defense", self.player.defense),
            ("range", self.player.range),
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
        """
        Return whether the indicator is visible and its semantic status. Never while the bot plays
        the game: everything goes on by itself, and its buttons (pause, speed, exit) take that place.
        """
        if self.is_bot_game:
            return False, None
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
        if not gm.consume_dirty():
            return False, False
        self.autosave()

        return True, self._follow_level()

    def _follow_level(self) -> bool:
        """
        Follow the game to its current level (a state of the server, a reward chosen): its map,
        its monster and the player on it.

        Returns:
            bool: True if the level changed.
        """
        board = self.game_manager.board()
        new_level, new_map = board.current_map_index, board.current_map
        if new_level is None or new_map is None or new_level == self.level:
            return False
        self.level = new_level
        self.current_map = new_map
        if new_map.monsters:
            self.monster = new_map.monsters[0]
        if 0 <= self.player_index < len(new_map.players):
            self.player = new_map.players[self.player_index]
        return True

    @property
    def partner_stats(self) -> Stats:
        """Les stats totales du partenaire (toutes à 0 sans partenaire)."""
        p = self.partner
        if p is None:
            return Stats(0, 0, 0, 0)
        return Stats(p.move_total, p.attack_total, p.defense_total, p.range_total)

    @property
    def partner_dice(self) -> tuple[int, int, int]:
        """Les 3 dés actuels du partenaire."""
        p = self.partner
        return p.dices if p is not None else (0, 0, 0)

    def heal_player(self) -> None:
        """Execute the heal reward action in StateEndLvl and advance state."""
        self.game_manager.execute(RewardHpAction(self.player_index))
        self._reward_chosen()
        self.game_manager.next()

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
        """Stop watching the bot: its clock and the computations of the bot partner stop, back to
        the main menu (the game is not saved)."""
        if self.navigation_manager is None:
            return
        if self.game_manager.bot_driver is not None:
            self.game_manager.bot_driver.cancel()
        self.game_manager.leave()
        self._bots_playing.value = False  # bot_delay 0: the clock of the screen stops (BotTimer)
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
        player is alive; by player 1 only in multiplayer. With a bot partner, not while the player
        is dead: the game waits for the heal of the next level (or is lost with the bot)."""
        between_turns = self.is_state_active(StateRollDice) or (
            self.is_state_active(StateMonster) and not self.is_game_over
        )
        dead_beside_its_bot = self.game_manager.has_partner_bot and self.player.hp <= 0
        return self.shows_settings and between_turns and not dead_beside_its_bot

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
            self.game_manager.next()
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
        return (
            self.is_state_active(StateAssignDice)
            and self.is_assign_dice_phase  # multiplayer: not once their dice are given
            and self.player_view_model.can_reroll
        )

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

    # --- The screen -------------------------------------------------------------------

    def refresh(self) -> None:
        """
        Publish the game as it is now, after each change (an action, a step of a bot, a state of the
        server): the screen redraws what differs from what it shows.
        """
        self._sync_dice()
        self.board_info.value = self._board_info()
        self.monster_info.value = self._monster_info()
        self.player_info.value = self._player_info()
        self.partner_info.value = self._partner_info()
        self.controls.value = self._controls()

    def _sync_dice(self) -> None:
        """The dice follow the game: assigned during the assignment of the player, in the tray otherwise."""
        assigning = self.is_assign_dice_phase
        if assigning and self.dice.assignment is None:
            self.dice.set_assignment(self.new_dice_assignment())
        elif not assigning and self.dice.assignment is not None:
            self.dice.set_assignment(None)
        self.dice.set_values(self.player_dice)

    def _board_info(self) -> BoardInfo:
        entities = (*self.current_map.monsters, *self.current_map.players)
        return BoardInfo(
            self.level,
            tuple((entity.hp, entity.posx, entity.posy) for entity in entities),
            self.move_zone,
            self.attack_zone,
        )

    def _monster_info(self) -> MonsterInfo:
        return MonsterInfo(self.level, self.turn_number, self.monster_name, self.monster_stats)

    def _player_info(self) -> PlayerInfo:
        return PlayerInfo(
            self.player_name,
            Stats(self.player.move, self.player.attack, self.player.defense, self.player.range),
            self.player_stats,
        )

    def _partner_info(self) -> PartnerInfo | None:
        partner = self.partner
        if partner is None:
            return None
        return PartnerInfo(
            self.partner_name,
            partner.hp,
            self.partner_stats,
            self.partner_dice,
        )

    def _controls(self) -> GameControls:
        """
        What the player can do now. Nothing while the popup of the end opens; nothing by hand in a
        game played by the bot (its own buttons take the place of the action button).
        """
        acting = not self._ending
        by_hand = acting and not self.is_bot_game
        waiting = WaitingButtonStatus.MONSTER_TURN if self._monster_turn else self.waiting_button_state[1]
        return GameControls(
            dice_shown=self._dice_shown(),
            skill_shown=self.is_state_active(StateAssignDice) and self.is_assign_dice_phase,
            assigning=by_hand and self.is_assign_dice_phase,
            can_roll_dice=acting and self.can_roll_dice,
            can_end_turn=acting and not self._monster_turn and self.can_end_turn,
            can_rollback=by_hand and self.can_rollback_last_action(),
            can_use_skill=by_hand and self.can_use_skill,
            can_save=acting and self.can_save,
            waiting=waiting,
        )

    def _dice_shown(self) -> bool:
        """The tray is shown while the dice are rolled and assigned (by this player, in multiplayer)."""
        phase = self.my_dice_phase
        if phase is not None:
            return phase in {"ROLL", "ASSIGN"}
        return self.is_state_active(StateRollDice) or self.is_state_active(StateAssignDice)

    def roll(self) -> None:
        """
        The Roll Dice button (or the bot): roll the dice, which roll on the screen before being placed.
        A dead solo player opens the end of the game instead.
        """
        if self.roll_dice():
            self._roll_on_screen()
        self.refresh()
        if self.is_game_over:
            self._end_if_over()

    def _roll_on_screen(self) -> None:
        """Show the dice just rolled rolling, then let them be assigned."""
        self._last_rolled_dice = self.player_dice
        self.dice.start_roll(self.player_dice, self.new_dice_assignment())

    def reroll(self) -> None:
        """
        The skill button (or the bot): roll the dice again with the skill, before they are assigned.
        In multiplayer, the new dice come from the server: they roll when they are received.
        """
        if self.use_skill() and not self.game_manager.is_multiplayer:
            self._roll_on_screen()
        self.refresh()

    def validate_dice(self) -> None:
        """The Assign Dice button (or the bot): give the dice to the stats once they are all placed."""
        assignment = self.dice.assignment
        if assignment is None or not assignment.is_complete:
            return
        if self.assign_dice(assignment):
            self.dice.set_assignment(None)
            self.refresh()

    def finish_turn(self) -> None:
        """
        The End Turn button (or the bot): the monsters play. In multiplayer, the server makes them
        play: the button waits for its answer (on_network_update). Alone, the end of the level or
        of the game opens if it came.
        """
        if not self.is_state_active(StatePlayer):
            return
        if self.game_manager.is_multiplayer:
            self.end_turn()
            self._monster_turn = not self.is_bot_game
            self.refresh()
            return
        if self.end_turn():
            self.refresh()
            self._end_if_over()

    def undo(self) -> None:
        """The undo button: cancel the last action of the player."""
        if self.rollback_last_action():
            self.refresh()

    def click_tile(self, column: int, row: int) -> None:
        """
        A click on a tile of the map, during the turn of the player: on the player, it hides or shows
        the zones; on a monster in the attack zone, it attacks it; elsewhere, the player moves there.

        Args:
            column (int): The column of the tile.
            row (int): The row of the tile.
        """
        if not self._ending and self.on_grid_click(column, row):
            self.refresh()

    def pause(self) -> None:
        """The gear: open the pause menu over the game."""
        self.open_pause_menu()

    def _end_if_over(self) -> None:
        """
        Once the game or the level is over, open its popup: the rewards of the level over the screen,
        which shows the last move behind them, the end of the game at the next frame, over the screen
        drawn with the last move. Nothing can be played while it is open.
        """
        if self._ending or not (self.is_won or self.should_open_end_level or self.is_game_over):
            return
        self._ending = True
        self.pause_menu.value = None  # a popup at a time
        if not self.is_won and self.should_open_end_level:
            self.open_end_level()
        else:
            self.tasks.later(self._open_end_game)
        self.refresh()

    def _open_end_game(self) -> None:
        if self.is_won:
            self.open_victory()
        elif self.is_game_over:
            self.open_game_over()

    def on_network_update(self) -> None:
        """
        Show a state sent by the game server (or a move of the bot partner): the new dice of the
        player roll, the map follows the level, and the end of the level or of the game opens.
        Back to the main menu if the other player has left the game.
        """
        if self._ending:
            return
        self.syncing.value = False
        self._monster_turn = False  # the answer of the server: the buttons follow the game again
        if self.leave_if_ended():
            return
        changed, _level_changed = self.sync_network_state()
        if changed:
            dice = self.player_dice
            if dice != self._last_rolled_dice and any(value > 0 for value in dice):
                self._roll_on_screen()
            self._last_rolled_dice = dice
        self.refresh()  # without change, the connection was cut or is back: only the buttons change
        if changed:
            self._end_if_over()

    def on_bot_step(self) -> None:
        """
        A tick of the timer of the bots (on the thread of the game loop): the bot partner plays its
        next step (it comes back like a move of a remote player), then the bot of the player, once
        the dice have stopped rolling. In the rewards popup, the bot chooses its reward; nothing is
        played while the pause menu is open, nor once the game is over.
        """
        end_level = self.end_level.value
        if end_level is not None:
            end_level.on_bot_step()
            return
        if self._ending or self.pause_menu.value is not None:
            return
        self.game_manager.play_partner_bot()
        driver = self.game_manager.bot_driver
        if driver is None:
            return
        step = driver.update(driver.speed.delay_ms, ready=not self.dice.rolling.value)
        if step is not None:
            self.play_bot_step(step)

    def play_bot_step(self, step: BotStep) -> None:
        """
        Play a step of the bot like a click of the player: same sounds, animations and popups.

        Args:
            step (BotStep): The step chosen by the bot.
        """
        action = step.action
        if step.kind is BotStepKind.ROLL:
            self.roll()
        elif step.kind is BotStepKind.SKILL:
            self.reroll()
        elif step.kind is BotStepKind.ASSIGN and isinstance(action, AssignDiceAction):
            self.dice.set_assignment(self.dice_assignment_of(action, step.skill))
            self.validate_dice()
        elif step.kind is BotStepKind.MOVE and isinstance(action, MoveAction):
            self._after_bot_action(self.move_player(action.new_x, action.new_y))
        elif step.kind is BotStepKind.ATTACK and isinstance(action, AttackAction):
            self._after_bot_action(self.attack_monster(action.monster))
        elif step.kind is BotStepKind.END_TURN:
            self.finish_turn()

    def _after_bot_action(self, done: bool) -> None:
        """Show a move or an attack of the bot; a refused action ends its turn."""
        if done:
            self.refresh()
            return
        driver = self.game_manager.bot_driver
        if driver is not None:
            driver.abandon_turn()

    def toggle_bot_pause(self) -> None:
        """Pause or resume the bot that plays the game."""
        driver = self.game_manager.bot_driver
        if driver is not None:
            driver.toggle_pause()
            self.bot_paused.value = driver.paused

    def toggle_bot_speed(self) -> None:
        """Switch the bot that plays the game between its normal and its fast speed."""
        driver = self.game_manager.bot_driver
        if driver is not None:
            driver.toggle_speed()
            self.bot_speed.value = driver.speed
