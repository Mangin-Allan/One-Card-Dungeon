"""The game screen: the map on the left, the monster, the player and the dice on the right."""

from collections.abc import Callable
from typing import TypeVar

from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from pygame.surface import Surface

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.Dynamic import Dynamic
from ocd_app.ui.controls.Loading import Loading
from ocd_app.ui.controls.PopupHost import PopupHost
from ocd_app.ui.controls.Ticker import Ticker
from ocd_app.ui.game.BoardArea import BoardArea
from ocd_app.ui.game.BotTimer import BotTimer
from ocd_app.ui.game.DiceLayer import DiceLayer
from ocd_app.ui.game.DiceTray import DiceTray
from ocd_app.ui.game.GameMap import GameMap
from ocd_app.ui.game.GamePictures import picture
from ocd_app.ui.game.GearButton import GearButton
from ocd_app.ui.game.MonsterPanel import MonsterPanel
from ocd_app.ui.game.PartnerPanel import PartnerPanel
from ocd_app.ui.game.PlayerPanel import PlayerPanel
from ocd_app.ui.game.WaitingButton import WaitingButton
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable, computed
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.ui.tutorial.TutorialSpotlight import TutorialSpotlight
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel
from ocd_app.view_models.game.model.GameControls import GameControls
from ocd_app.view_models.game.model.PartnerInfo import PartnerInfo
from ocd_app.view_models.game.model.WaitingButtonStatus import WaitingButtonStatus
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel
from ocd_app.views.ComposedView import ComposedView
from ocd_app.views.game.EndGamePopupView import EndGamePopupView
from ocd_app.views.game.EndLevelPopupView import EndLevelPopupView
from ocd_app.views.game.PauseMenuPopupView import PauseMenuPopupView

T = TypeVar("T")


class GameView(ComposedView):
    """
    The game screen: the map on the left, the monster, the player and the dice on the right.

    A turn goes through its states with one action button: roll the dice, click or drag each die
    to a stat (move, attack, defense), play on the grid, then let the monster play.
    Before the dice are assigned, the skill button rolls them again (witch, barbarian),
    and a ranger can drop a die on the range instead of the move.
    The gear opens the pause menu, only between two turns.

    The view only describes the screen: the view model publishes what it shows after each change
    of the game, and the nodes redraw what changed. The states of the game server, and the steps
    of the bots (at the ticks of their timer), are applied on the thread of the game loop. The
    popups (the pause menu, the rewards of the end of the level, the end of the game) are shown
    over the darkened game by a ``PopupHost``, while the view model publishes their view model.

    Attributes:
        SCREEN_MARGIN (int): The space between the edges of the screen and its content.
        RIGHT_PANEL_WIDTH (int): The width of the right column.
        MONSTER_PANEL_HEIGHT (int): The height of the monster panel.
        PLAYER_PANEL_HEIGHT (int): The height of the player panel.
        DICE_SIZE (int): The size of a die.
        TRAY_HEIGHT (int): The height of the tray of the dice.
        ACTION_BUTTON_SIZE (tuple[int, int]): The size of the action button.
        ROLLBACK_BUTTON_SIZE (tuple[int, int]): The size of the button that cancels the last action.
        SKILL_BUTTON_WIDTH (int): The width of the skill button, beside the dice.
        SETTINGS_BUTTON_SIZE (int): The size of the gear.
        PARTNER_PANEL_HEIGHT (int): The height of the panel of the partner, under the map.
        SPECTATOR_BUTTON_GAP (int): The space between the buttons of a game played by the bot.
        view_model (GameViewModel): The game.
        map (GameMap): The map.
        partner_panel (PartnerPanel | None): The other player, under the map (None in a solo game).
        monster_panel (MonsterPanel), player_panel (PlayerPanel), dice_tray (DiceTray): The right column.
        dice (DiceLayer): The dice, over the panels.
        action_buttons (dict[type[AbcState], ButtonNode]): The action button of each state (one
            button rolls the dice, in StateRollDice and StateMonster).
        waiting_button (WaitingButton): What the player waits for, in place of the action button.
        spectator_buttons (list[ButtonNode]): Pause, speed and exit, in a game played by the bot.
        rollback_button (ButtonNode): Cancels the last action.
        skill_button (ButtonNode | None): Rolls the dice again (witch, barbarian), None for the others.
        settings_button (GearButton): Opens the pause menu.
    """

    SCREEN_MARGIN = 16
    RIGHT_PANEL_WIDTH = 288
    MONSTER_PANEL_HEIGHT = 148
    PLAYER_PANEL_HEIGHT = 152
    DICE_SIZE = 44
    TRAY_HEIGHT = DICE_SIZE + 32
    ACTION_BUTTON_SIZE = (232, 48)
    ROLLBACK_BUTTON_SIZE = (48, 48)
    SKILL_BUTTON_WIDTH = 88
    SETTINGS_BUTTON_SIZE = 32
    PARTNER_PANEL_HEIGHT = 124
    SPECTATOR_BUTTON_GAP = 8

    def __init__(
        self,
        screen: Surface,
        navigation_manager: NavigationManager,
        game_manager: IGameManagerService,
    ) -> None:
        """
        Create the screen of a game and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
            game_manager (IGameManagerService): The game.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = GameViewModel(game_manager, navigation_manager=navigation_manager)
        self.skill_button: ButtonNode | None = None
        self.partner_panel: PartnerPanel | None = None
        self.spectator_buttons: list[ButtonNode] = []
        super().__init__(screen, navigation_manager)

    def _controls(self, pick: Callable[[GameControls], T]) -> Readable[T]:
        """A part of what the player can do, followed: only the nodes bound to it change with it."""
        return self.view_model.screen.controls.map(pick)

    def compose(self) -> Node:
        """The map (with the partner under it) on the left, the right column, the popups and the loading veil."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        self.map = GameMap(theme, vm)
        if vm.context.partner is not None:
            self.partner_panel = PartnerPanel(
                theme, vm.screen.partner_info, dice_title=text("game_partner_dice"), height=self.PARTNER_PANEL_HEIGHT
            )
        board = BoardArea(self.map, self.partner_panel, gap=theme.GRID, partner_height=self.PARTNER_PANEL_HEIGHT)
        return Decor(theme, children=[
            Row(
                padding=Insets.all(self.SCREEN_MARGIN),
                gap=theme.GRID,
                children=[board, self._right_column()],
            ),
            Ticker(vm.screen.dice.tick),  # the roll of the dice
            Dynamic(vm.popups.pause_menu, self._pause_menu),
            Dynamic(vm.popups.end_level, self._end_level),
            Dynamic(vm.popups.end_game, self._end_game),
            Loading(theme, text("game_syncing"), visible=vm.screen.syncing),
            # Last: a popup takes the events of the screen, not the ticks of the bots (they choose
            # their reward in the popup of the end of the level).
            BotTimer(vm.bot.bot_delay, vm.bot.on_bot_step),
        ])

    def _pause_menu(self, popup: PauseMenuViewModel | None) -> Node | None:
        if popup is None:
            return None
        targets: dict[str, tuple[Node, ...]] = {
            "map": (self.map,),
            "energy": (self.dice_tray, self.player_panel),
            "player": (self.player_panel,),
            "combat": (self.map, self.monster_panel, self.player_panel),
            "monsters": (self.map, self.monster_panel),
            "level": (self.map, self.monster_panel),
        }
        view = PauseMenuPopupView(self.theme, popup, targets)
        spotlight = TutorialSpotlight(
            self.theme,
            popup.tutorial_step,
            targets,
            tuple(target_name for _, _, target_name in view.TUTORIAL_STEPS),
        )
        return PopupHost(view, veil=spotlight)

    def _end_level(self, popup: EndLvlViewModel | None) -> Node | None:
        return None if popup is None else PopupHost(EndLevelPopupView(self.theme, popup), veil=True)

    def _end_game(self, popup: EndGameViewModel | None) -> Node | None:
        return None if popup is None else PopupHost(EndGamePopupView(self.theme, popup), veil=True)

    def _right_column(self) -> Node:
        """From the top: the monster, the player, the dice; the action buttons at the bottom; the dice over all."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        self.monster_panel = MonsterPanel(theme, vm.screen.monster_info, height=self.MONSTER_PANEL_HEIGHT)
        self.settings_button = GearButton(
            theme,
            vm.popups.open_pause_menu,
            size=self.SETTINGS_BUTTON_SIZE,
            enabled=self._controls(lambda controls: controls.can_save),
            visible=vm.phase.shows_settings,
        )
        self.player_panel = PlayerPanel(
            theme,
            vm.screen.player_info,
            vm.screen.dice.available_slots,
            default_name=text("game_player_default"),
            die_size=self.DICE_SIZE,
            height=self.PLAYER_PANEL_HEIGHT,
        )
        dice_shown = self._controls(lambda controls: controls.dice_shown)
        self.dice_tray = DiceTray(theme, text("game_dice"), die_size=self.DICE_SIZE, visible=dice_shown)
        self.dice = DiceLayer(vm.screen.dice, self.dice_tray, self.player_panel, enabled=vm.screen.can_place_dice, visible=dice_shown)
        return Node(width=self.RIGHT_PANEL_WIDTH, children=[
            Column(children=[
                Node(height=self.MONSTER_PANEL_HEIGHT, children=[
                    self.monster_panel,
                    Align(self.settings_button, anchor="top-right", margin=Insets(0, 4, 4, 0)),
                ]),
                Spacer(height=theme.GRID),
                self.player_panel,
                Spacer(height=theme.GRID),
                self._tray_row(),
            ]),
            Align(self._action_row(), anchor="bottom"),
            self.dice,
        ])

    def _tray_row(self) -> Node:
        """The tray of the dice, and the skill button on its right for a character who rolls them again."""
        theme, vm = self.theme, self.view_model
        if not vm.player_view_model.has_reroll_skill:
            return Node(height=self.TRAY_HEIGHT, children=[self.dice_tray])
        self.skill_button = ButtonNode(
            theme,
            self.i18n.getValue("game_skill"),
            vm.commands.reroll,
            enabled=vm.screen.can_reroll,
            visible=self._controls(lambda controls: controls.skill_shown),
            width=self.SKILL_BUTTON_WIDTH,
            height=self.DICE_SIZE,
        )
        skill_area = self.SKILL_BUTTON_WIDTH + 2 * theme.GRID
        return Row(height=self.TRAY_HEIGHT, children=[
            Node(children=[self.dice_tray]),  # a row skips a hidden child: the dice need the tray placed
            Node(width=skill_area, children=[
                Align(self.skill_button, anchor="top-right", margin=Insets(0, DiceTray.DICE_TOP, theme.GRID, 0)),
            ]),
        ])

    def _action_row(self) -> Node:
        """The undo button, then the action button of the state (or what the player waits for)."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        width, height = self.ACTION_BUTTON_SIZE

        def action(label: str, on_click: Callable[[], object], shown: Readable[bool], primary: bool = False) -> ButtonNode:
            return ButtonNode(theme, text(label), on_click, primary=primary, visible=shown, width=width, height=height)

        roll = action("game_roll_dice", vm.commands.roll, self._controls(lambda controls: controls.can_roll_dice), primary=True)
        assign = action("game_assign_dice", vm.commands.validate_dice, vm.screen.can_validate_dice)
        end_turn = action("game_player_end_turn", vm.commands.finish_turn, self._controls(lambda controls: controls.can_end_turn))
        self.action_buttons: dict[type[AbcState], ButtonNode] = {
            StateRollDice: roll,
            StateAssignDice: assign,
            StatePlayer: end_turn,
            StateMonster: roll,
        }
        waiting = self._controls(lambda controls: controls.waiting)
        self.waiting_button = WaitingButton(
            theme,
            computed(lambda: self._waiting_text(waiting.value, vm.screen.partner_info.value), waiting, vm.screen.partner_info),
            width=width,
            height=height,
            visible=waiting.map(lambda status: status is not None),
        )
        if vm.context.is_bot_game:
            self.spectator_buttons = [
                ButtonNode(
                    theme,
                    vm.bot.bot_paused.map(lambda paused: text("game_bot_play" if paused else "game_bot_pause")),
                    vm.bot.toggle_bot_pause,
                    primary=True,
                ),
                ButtonNode(theme, vm.bot.bot_speed.map(lambda speed: speed.label), vm.bot.toggle_bot_speed),
                ButtonNode(theme, text("game_bot_exit"), vm.bot.leave_bot_game),
            ]
        actions = Node(width=width, children=[
            roll,
            assign,
            end_turn,
            self.waiting_button,
            Row(gap=self.SPECTATOR_BUTTON_GAP, children=self.spectator_buttons),
        ])
        rollback_width, rollback_height = self.ROLLBACK_BUTTON_SIZE
        self.rollback_button = ButtonNode(
            theme,
            "",
            vm.commands.undo,
            icon=picture("undo", (24, 24)),
            visible=self._controls(lambda controls: controls.can_rollback),
            width=rollback_width,
            height=rollback_height,
        )
        # In its own node: the action button keeps its place when the undo button is hidden.
        return Row(height=height, gap=theme.GRID, children=[
            Node(width=rollback_width, children=[self.rollback_button]),
            actions,
        ])

    def _waiting_text(self, status: WaitingButtonStatus | None, partner: PartnerInfo | None) -> str:
        """What the player waits for, translated (the partner by their pseudo)."""
        text = self.i18n.getValue
        pseudo = partner.name.upper() if partner is not None else ""
        if status is WaitingButtonStatus.RECONNECTING:
            return text("game_reconnecting")
        if status is WaitingButtonStatus.SPECTATING:
            return text("game_spectating")
        if status is WaitingButtonStatus.WAITING_FOR_PARTNER:
            return text("game_waiting_for_partner").format(partner=pseudo)
        if status is WaitingButtonStatus.PARTNER_TURN:
            return text("game_partner_turn").format(partner=pseudo)
        if status is WaitingButtonStatus.MONSTER_TURN:
            return text("game_monster_turn")
        return ""

    def dispose(self) -> None:
        """The screen goes away: its map stops following the entities of the game, which goes on."""
        super().dispose()
        self.map.release()
