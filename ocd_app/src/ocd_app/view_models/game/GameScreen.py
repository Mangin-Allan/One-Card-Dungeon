"""What the game screen shows, published in its observables."""

from ocd_app.ui.Observable import Observable, Readable, computed
from ocd_app.view_models.DiceTrayViewModel import DiceTrayViewModel
from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.GameInfo import GameInfo
from ocd_app.view_models.game.GamePhase import GamePhase
from ocd_app.view_models.game.GamePopups import GamePopups
from ocd_app.view_models.game.GameTurn import GameTurn
from ocd_app.view_models.game.model.BoardInfo import BoardInfo
from ocd_app.view_models.game.model.GameControls import GameControls
from ocd_app.view_models.game.model.MonsterInfo import MonsterInfo
from ocd_app.view_models.game.model.PartnerInfo import PartnerInfo
from ocd_app.view_models.game.model.PlayerInfo import PlayerInfo
from ocd_app.view_models.game.model.Stats import Stats
from ocd_app.view_models.game.model.WaitingButtonStatus import WaitingButtonStatus
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateRollDice import StateRollDice


class GameScreen:
    """
    What the screen shows, in observables: after each change of the game, ``refresh`` publishes
    it again, and only the parts that changed are redrawn.

    Attributes:
        dice (DiceTrayViewModel): The dice of the player: their roll, and where they are placed.
        board_info, monster_info, player_info, partner_info, controls (Observable): What the map,
            the panels and the buttons show (see view_models/game/model).
        syncing (Observable[bool]): Whether the screen waits for the first state of the game server.
        can_validate_dice, can_place_dice, can_reroll (Readable[bool]): Whether the dice, placed,
            can be given to the stats, whether they can be placed, and whether the skill can roll
            them again now (never while they roll).
        monster_turn (bool): In multiplayer, the turn is ended: the server makes the monsters play.
        last_rolled_dice (tuple[int, ...]): The dice seen: a new roll is shown rolling.

    Methods:
        refresh(self) -> None:
            Publish the game as it is now.
        roll_on_screen(self) -> None:
            Show the dice just rolled rolling, then let them be assigned.
    """

    def __init__(
        self,
        context: GameContext,
        info: GameInfo,
        phase: GamePhase,
        turn: GameTurn,
        popups: GamePopups,
    ) -> None:
        """
        Publish the game as it is when the screen opens.

        Args:
            context (GameContext): The game seen by the screen.
            info (GameInfo): What the panels and the map show.
            phase (GamePhase): What the player can do now.
            turn (GameTurn): The assignment of the dice of the character of the player.
            popups (GamePopups): Whether the end of the level or of the game is open.
        """
        self.context = context
        self.info = info
        self.phase = phase
        self.turn = turn
        self.popups = popups
        self.dice = DiceTrayViewModel()
        self.monster_turn = False
        self.last_rolled_dice: tuple[int, ...] = info.player_dice
        self._sync_dice()
        self.board_info: Observable[BoardInfo] = Observable(self._board_info())
        self.monster_info: Observable[MonsterInfo] = Observable(self._monster_info())
        self.player_info: Observable[PlayerInfo] = Observable(self._player_info())
        self.partner_info: Observable[PartnerInfo | None] = Observable(self._partner_info())
        self.controls: Observable[GameControls] = Observable(self._controls())
        game_manager = context.game_manager
        self.syncing: Observable[bool] = Observable(game_manager.is_multiplayer and not game_manager.synced)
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

    def roll_on_screen(self) -> None:
        """Show the dice just rolled rolling, then let them be assigned."""
        self.last_rolled_dice = self.info.player_dice
        self.dice.start_roll(self.info.player_dice, self.turn.new_dice_assignment())

    def _sync_dice(self) -> None:
        """The dice follow the game: assigned during the assignment of the player, in the tray otherwise."""
        assigning = self.phase.is_assign_dice_phase
        if assigning and self.dice.assignment is None:
            self.dice.set_assignment(self.turn.new_dice_assignment())
        elif not assigning and self.dice.assignment is not None:
            self.dice.set_assignment(None)
        self.dice.set_values(self.info.player_dice)

    def _board_info(self) -> BoardInfo:
        current_map = self.context.current_map
        entities = (*current_map.monsters, *current_map.players)
        return BoardInfo(
            self.context.level,
            tuple((entity.hp, entity.posx, entity.posy) for entity in entities),
            self.info.move_zone,
            self.info.attack_zone,
        )

    def _monster_info(self) -> MonsterInfo:
        info = self.info
        return MonsterInfo(self.context.level, info.turn_number, info.monster_name, info.monster_stats)

    def _player_info(self) -> PlayerInfo:
        player = self.context.player
        return PlayerInfo(
            self.info.player_name,
            Stats(player.move, player.attack, player.defense, player.range),
            self.info.player_stats,
        )

    def _partner_info(self) -> PartnerInfo | None:
        partner = self.context.partner
        if partner is None:
            return None
        return PartnerInfo(self.info.partner_name, partner.hp, self.info.partner_stats, self.info.partner_dice)

    def _controls(self) -> GameControls:
        """
        What the player can do now. Nothing while the popup of the end opens; nothing by hand in a
        game played by the bot (its own buttons take the place of the action button).
        """
        phase = self.phase
        acting = not self.popups.ending
        by_hand = acting and not self.context.is_bot_game
        waiting = WaitingButtonStatus.MONSTER_TURN if self.monster_turn else phase.waiting_button_state[1]
        return GameControls(
            dice_shown=self._dice_shown(),
            skill_shown=self.context.is_state_active(StateAssignDice) and phase.is_assign_dice_phase,
            assigning=by_hand and phase.is_assign_dice_phase,
            can_roll_dice=acting and phase.can_roll_dice,
            can_end_turn=acting and not self.monster_turn and phase.can_end_turn,
            can_rollback=by_hand and phase.can_rollback_last_action(),
            can_use_skill=by_hand and phase.can_use_skill,
            can_save=acting and phase.can_save,
            waiting=waiting,
        )

    def _dice_shown(self) -> bool:
        """The tray is shown while the dice are rolled and assigned (by this player, in multiplayer)."""
        dice_phase = self.context.my_dice_phase
        if dice_phase is not None:
            return dice_phase in {"ROLL", "ASSIGN"}
        return self.context.is_state_active(StateRollDice) or self.context.is_state_active(StateAssignDice)
