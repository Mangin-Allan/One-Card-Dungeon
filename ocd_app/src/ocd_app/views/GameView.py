"""The game screen: the map on the left, the monster, the player and the dice on the right."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.LoadingOverlay import LoadingOverlay
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.components.PlayerPanelFactory import PlayerPanelFactory
from ocd_app.components.SettingsButton import SettingsButton
from ocd_app.components.TextLayout import fit_text_font
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_app.surfaces.EntitySurface import EntitySurface
from ocd_app.surfaces.MapSurface import MapSurface
from ocd_app.view_models.BotEvents import BOT_STEP_READY
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.GameViewModel import GameViewModel, WaitingButtonStatus
from ocd_app.views.AbcView import AbcView
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

NETWORK_STATE_UPDATED: int = pygame.event.custom_type()


class GameView(AbcView):
    """
    The game screen: the map on the left, the monster, the player and the dice on the right.

    A turn goes through its states with one action button: roll the dice, click or drag each die
    to a stat (move, attack, defense), play on the grid, then let the monster play.
    Before the dice are assigned, the skill button rolls them again (witch, barbarian),
    and a ranger can drop a die on the range instead of the move.
    The gear opens the pause menu, only before the dice are rolled.
    """

    MAP_TOP = 16
    SCREEN_MARGIN = 16
    RIGHT_PANEL_WIDTH = 288
    CARD_WIDTH = 64
    CARD_GAP = 5
    MONSTER_PANEL_HEIGHT = 148
    PLAYER_PANEL_HEIGHT = 152
    DICE_SIZE = 44
    ACTION_BUTTON_SIZE = (232, 48)
    ROLLBACK_BUTTON_SIZE = (48, 48)
    SKILL_BUTTON_WIDTH = 56
    SETTINGS_BUTTON_SIZE = 32
    VEIL_ALPHA = 90  # opacity of the veils over the tiles (move zone, monsters in range)
    VEIL_BORDER_ALPHA = 200
    VEIL_THICK_BORDER = 4  # frame of the monsters in range, which are red like their veil
    PARTNER_PANEL_HEIGHT = 124
    SPECTATOR_BUTTON_GAP = 8

    def __init__(
        self,
        screen: Surface,
        navigation_manager: NavigationManager,
        game_manager: IGameManagerService,
    ) -> None:
        self.screen = screen
        self.i18n = InternationalisationService.getInstance()
        # Last mouse position on the canvas: pygame.mouse gives window pixels, wrong once stretched.
        self._mouse_pos: tuple[int, int] = (-1, -1)
        self.view_model = GameViewModel(game_manager, navigation_manager=navigation_manager)
        self.theme: Theme = navigation_manager.theme
        self._monster_image = pygame.transform.scale(
            self._get_asset(self.view_model.monster_name.lower()), (48, 48)
        )
        self._stat_assets = {
            stat.icon_name: pygame.transform.scale(
                self._get_asset(stat.icon_name), (24, 24)
            )
            for stat in self.view_model.monster_stats
        }
        self._dice_asset = pygame.transform.scale(
            self._get_asset("dice_black"), (self.DICE_SIZE, self.DICE_SIZE)
        )
        self._pip_assets = {
            value: pygame.transform.scale(
                self._get_asset(f"pips_{value}"), (self.DICE_SIZE, self.DICE_SIZE)
            )
            for value in range(1, 7)
        }
        self._undo_asset = pygame.transform.scale(self._get_asset("undo"), (24, 24))
        self._dice_animation: DiceRollAnimation | None = None
        self._dice_assignment: DiceAssignmentViewModel | None = None
        self._dragged_die: int | None = None
        self._drag_pos: tuple[int, int] = (0, 0)
        self._drag_start_pos: tuple[int, int] = (0, 0)
        self._drag_moved: bool = False

        self.changed: list[Rect] = []
        self.map = MapSurface(
            self.view_model.current_map,
            self.view_model.level,
            self.changed,
            self.view_model.player_index,
        )
        self._layout()
        self._last_rolled_dice: tuple[int, ...] = tuple(self.view_model.player_dice)

        is_mp = getattr(game_manager, "is_multiplayer", False)
        already_synced = bool(getattr(game_manager, "synced", False))

        self._loading: LoadingOverlay | None = (
            LoadingOverlay(self.theme, self.i18n.getValue("game_syncing"))
            if (is_mp and not already_synced)
            else None
        )
        game_manager.set_on_state_updated(self._post_network_update)

        self._waiting_elapsed_ms: int = 0
        if game_manager.bot_driver is not None:
            pygame.time.set_timer(BOT_STEP_READY, game_manager.bot_driver.speed.delay_ms)
        super().__init__(screen, navigation_manager)

    @staticmethod
    def _post_network_update() -> None:
        """Post a thread-safe Pygame event when a multiplayer state update arrives."""
        if pygame.get_init():
            pygame.event.post(pygame.event.Event(NETWORK_STATE_UPDATED))

    def _layout(self) -> None:
        """Place what depends on the size of the screen: the buttons, the background and the map."""
        self.action_buttons = self._create_action_buttons()
        width, height = self.ACTION_BUTTON_SIZE
        right_col = self._get_right_column_rect()
        shared_rect = Rect(
            right_col.right - width,
            right_col.bottom - height,
            width,
            height,
        )
        rollback_width, rollback_height = self.ROLLBACK_BUTTON_SIZE
        rollback_rect = Rect(
            shared_rect.left - self.theme.GRID - rollback_width,
            shared_rect.top,
            rollback_width,
            rollback_height,
        )
        self.rollback_button = Button(
            rollback_rect, self.theme, "", self._on_rollback_last_action
        )
        self._waiting_button = Button(
            shared_rect,
            self.theme,
            self.i18n.getValue("game_waiting"),
            lambda: None,
            primary=False,
        )
        self._waiting_button_base_label = self._waiting_button.label
        self._waiting_button.enabled = False
        self.spectator_buttons = self._create_spectator_buttons(shared_rect)
        self.settings_button = self._create_settings_button()
        self.player_panel = PlayerPanelFactory.create(
            self.view_model.player_view_model,
            self._get_player_panel_rect(),
            self.theme,
            self._stat_assets,
            self._render_die_surface,
            (self.CARD_WIDTH, self.CARD_GAP),
            self.DICE_SIZE,
            self._get_skill_button_rect(),
            self._on_skill,
        )
        self._sync_action_buttons()
        self._background = Surface(self.screen.get_size())
        self._background.fill(self.theme.CHARBON)
        PixelFrame(self._background.get_rect(), self.theme).draw(self._background)
        self._cached_display_map: Surface | None = None
        self._cached_map_rect: Rect | None = None

    def resize(self, screen: Surface) -> bool:
        """Lay out again on a screen of another shape, keeping the game."""
        self.screen = screen
        self._layout()
        self.refresh()
        return True

    def update(self, dt_ms: int) -> None:
        """Advance animations and redraw when dice faces, loading or network state change."""
        if self._loading is not None:
            if self._loading.update(dt_ms):
                self.refresh()
            return

        if self._waiting_button.enabled:
            prev_dots = (self._waiting_elapsed_ms // 300) % 4
            self._waiting_elapsed_ms += dt_ms
            new_dots = (self._waiting_elapsed_ms // 300) % 4
            if prev_dots != new_dots:
                self._waiting_button.label = (
                    f"{self._waiting_button_base_label}{'.' * new_dots}"
                )
                self.refresh_rects([self._waiting_button.rect])

        if self._dice_animation is None:
            return
        changed_dice = self._dice_animation.advance(dt_ms)
        tray_rects = self._get_tray_die_rects()
        if self._dice_animation.finished:
            self._dice_animation = None
            self._sync_action_buttons()
            self.refresh_rects([
                *tray_rects,
                self.action_buttons[StateAssignDice].rect,
                self.rollback_button.rect,
                *(button.rect for button in self.player_panel.buttons),
            ])
        elif changed_dice:
            self.refresh_rects([tray_rects[i] for i in changed_dice])

    def _on_bot_step_ready(self) -> None:
        """Consume a timer event: bot actions are executed on Pygame's main thread."""
        driver = self.view_model.game_manager.bot_driver
        if driver is None:
            return
        step = driver.update(driver.speed.delay_ms, ready=self._dice_animation is None)
        if step is not None:
            self._play_bot_step(step)

    def _play_bot_step(self, step: BotStep) -> None:
        """Play a step of the bot like a click of the player: same sounds, animations and popups."""
        action = step.action
        if step.kind is BotStepKind.ROLL:
            self._on_roll_dice()
        elif step.kind is BotStepKind.SKILL:
            self._on_skill()
        elif step.kind is BotStepKind.ASSIGN and isinstance(action, AssignDiceAction):
            self._dice_assignment = self.view_model.dice_assignment_of(action, step.skill)
            self._on_assign_dice()
        elif step.kind is BotStepKind.MOVE and isinstance(action, MoveAction):
            self._after_bot_action(self.view_model.move_player(action.new_x, action.new_y))
        elif step.kind is BotStepKind.ATTACK and isinstance(action, AttackAction):
            self._after_bot_action(self.view_model.attack_monster(action.monster))
        elif step.kind is BotStepKind.END_TURN:
            self._on_end_turn()

    def _after_bot_action(self, done: bool) -> None:
        """Redraw after a move or an attack of the bot; a refused action ends its turn."""
        driver = self.view_model.game_manager.bot_driver
        if not done:
            if driver is not None:
                driver.abandon_turn()
            return
        self.changed.extend(self.map.draw_changed())
        self._cached_display_map = None
        self._cached_map_rect = None
        _, map_rect = self._get_display_map()
        self.refresh_rects([map_rect, self._get_monster_panel_rect(), self._get_player_panel_rect()])

    def draw(self) -> None:
        """Draw the whole screen from the state: background, map, panels, dice and buttons."""
        self.screen.blit(self._background, (0, 0))
        map_surface, map_rect = self._get_display_map()
        self.screen.blit(map_surface, map_rect)
        self._draw_veil(self.view_model.move_zone, self.theme.VERT_ZONE)
        self._draw_veil(self.view_model.attack_zone, self.theme.ROUGE_HORREUR, border=self.theme.ROUGE_HORREUR_CLAIR)
        self._draw_monster_panel()
        self.player_panel.draw(
            self.screen,
            self.view_model.player_base_stats,
            self.view_model.player_stats,
            self._dice_assignment,
            self._dragged_die,
            self.view_model.player_name or self.i18n.getValue("game_player_default"),
        )
        self._draw_player_dice()
        for button in set(self.action_buttons.values()):
            if button.enabled:
                button.draw(self.screen)
        if self.rollback_button.enabled:
            self.rollback_button.draw(self.screen)
            self.screen.blit(
                self._undo_asset,
                self._undo_asset.get_rect(center=self.rollback_button.rect.center),
            )
        if self.view_model.is_state_active(StateAssignDice):
            self.player_panel.draw_buttons(self.screen)
        if self._waiting_button.enabled:
            self._waiting_button.draw(self.screen)
        for button in self.spectator_buttons:
            button.draw(self.screen)
        if self.view_model.shows_settings:
            self.settings_button.draw(self.screen)
        self._draw_dragged_die()
        self._draw_partner_panel()

        if self._loading is not None:
            self._loading.draw(self.screen)

    # --- Layout & Rect helpers -----------------------------------------------

    def _get_display_map(self) -> tuple[Surface, Rect]:
        """Return the map scaled to fill the left half of the screen."""
        if self.changed or self._cached_display_map is None or self._cached_map_rect is None:
            self.map.draw_changed()
            self.changed.clear()

            partner_offset = (self.PARTNER_PANEL_HEIGHT + self.theme.GRID) if self.view_model.partner is not None else 0
            available_height = self.screen.get_height() - 2 * self.SCREEN_MARGIN - partner_offset
            available_width = (
                self.screen.get_width()
                - 2 * self.SCREEN_MARGIN
                - self.RIGHT_PANEL_WIDTH
                - self.theme.GRID
            )
            scale = min(
                1.0,
                available_width / self.map.get_width(),
                available_height / self.map.get_height(),
            )
            size = (
                max(1, round(self.map.get_width() * scale)),
                max(1, round(self.map.get_height() * scale)),
            )
            display_map = (
                self.map
                if size == self.map.get_size()
                else pygame.transform.scale(self.map, size)
            )
            self._cached_display_map = display_map
            self._cached_map_rect = display_map.get_rect(
                topleft=(self.SCREEN_MARGIN, self.MAP_TOP)
            )
        return self._cached_display_map, self._cached_map_rect

    def _get_partner_panel_rect(self) -> Rect:
        _, map_rect = self._get_display_map()
        available_width = (
            self.screen.get_width()
            - 2 * self.SCREEN_MARGIN
            - self.RIGHT_PANEL_WIDTH
            - self.theme.GRID
        )
        return Rect(
            self.SCREEN_MARGIN,
            map_rect.bottom + self.theme.GRID,
            available_width,
            self.PARTNER_PANEL_HEIGHT,
        )

    def _draw_partner_panel(self) -> None:
        """Affiche le nom, les 4 stats et les 3 dés du partenaire sous la carte en multijoueur."""
        partner = self.view_model.partner
        if partner is None:
            return

        panel_rect = self._get_partner_panel_rect()
        PixelFrame(
            panel_rect,
            self.theme,
            fill=self.theme.FER_NOIR,
            border=self.theme.CUIVRE,
            decorative_corners=False,
        ).draw(self.screen)

        title_font = self.theme.get_font(self.theme.GRID * 2)
        stat_font = self.theme.get_font(self.theme.GRID * 2)

        header_width = panel_rect.width - 12 - 28 - 12 - 12
        header_font = fit_text_font(
            self.view_model.partner_name,
            self.theme.get_font,
            header_width,
            self.theme.GRID * 2,
            self.theme.GRID,
        )
        header_surf = header_font.render(self.view_model.partner_name, True, self.theme.CUIVRE_TEXTE)
        self.screen.blit(header_surf, (panel_rect.left + 12, panel_rect.top + 8))

        # Son dé bleu, comme sur la carte : sa couleur et ses PV (vide une fois mort)
        partner_die = pygame.transform.scale(EntitySurface.die_image(partner, self.theme.DE_PARTENAIRE), (28, 28))
        self.screen.blit(partner_die, (panel_rect.right - 12 - 28, panel_rect.top + 8))

        stats = self.view_model.partner_stats
        col_width = (panel_rect.width - 24) // max(1, len(stats))
        stat_y = panel_rect.top + 38
        for idx, (_, val, icon_name) in enumerate(stats):
            x = panel_rect.left + 12 + idx * col_width
            icon = self._stat_assets[icon_name]
            self.screen.blit(icon, (x, stat_y))
            val_surf = stat_font.render(str(val), True, self.theme.OS_CLAIR)
            self.screen.blit(val_surf, (x + 28, stat_y + 2))

        mini_die_size = 32
        dice_values = self.view_model.partner_dice
        dice_y = panel_rect.top + 76
        dice_x = panel_rect.left + 12

        dice_label = title_font.render(
            self.i18n.getValue("game_partner_dice"), True, self.theme.GRIS_TEXTE
        )
        self.screen.blit(dice_label, (dice_x, dice_y + 6))
        dice_x += dice_label.get_width() + 12

        for i, val in enumerate(dice_values):
            die_surf = pygame.transform.scale(self._render_die_surface(val), (mini_die_size, mini_die_size))
            self.screen.blit(die_surf, (dice_x + i * (mini_die_size + 10), dice_y))

    def _get_right_column_rect(self) -> Rect:
        return Rect(
            self.screen.get_width() - self.SCREEN_MARGIN - self.RIGHT_PANEL_WIDTH,
            self.MAP_TOP,
            self.RIGHT_PANEL_WIDTH,
            self.screen.get_height() - 2 * self.SCREEN_MARGIN,
        )

    def _get_monster_panel_rect(self) -> Rect:
        right_col = self._get_right_column_rect()
        return Rect(
            right_col.left,
            right_col.top,
            right_col.width,
            self.MONSTER_PANEL_HEIGHT,
        )

    def _get_player_panel_rect(self) -> Rect:
        monster_panel = self._get_monster_panel_rect()
        return Rect(
            monster_panel.left,
            monster_panel.bottom + self.theme.GRID,
            monster_panel.width,
            self.PLAYER_PANEL_HEIGHT,
        )

    def _get_dice_tray_panel_rect(self) -> Rect:
        player_panel = self._get_player_panel_rect()
        return Rect(
            player_panel.left,
            player_panel.bottom + self.theme.GRID,
            player_panel.width,
            self.DICE_SIZE + 32,
        )

    def _get_slot_rects(self) -> dict[DiceSlot, Rect]:
        """Return the drop rectangles of the slots shown, each inside its player card."""
        return self.player_panel.slot_rects(self._slot_order())

    def _get_tray_die_rects(self) -> list[Rect]:
        """Return the screen rectangles of the 3 dice aligned horizontally on the right."""
        tray_panel = self._get_dice_tray_panel_rect()
        count = len(self.view_model.player_dice)
        gap = 8
        total_width = count * self.DICE_SIZE + max(0, count - 1) * gap
        start_x = tray_panel.centerx - total_width // 2
        y = tray_panel.top + 24
        return [
            Rect(
                start_x + index * (self.DICE_SIZE + gap),
                y,
                self.DICE_SIZE,
                self.DICE_SIZE,
            )
            for index in range(count)
        ]

    def _get_skill_button_rect(self) -> Rect:
        """Return the skill button, on the right of the dice in the tray."""
        tray_panel = self._get_dice_tray_panel_rect()
        return Rect(
            tray_panel.right - self.SKILL_BUTTON_WIDTH - 8,
            tray_panel.top + 24,
            self.SKILL_BUTTON_WIDTH,
            self.DICE_SIZE,
        )

    def _slot_order(self) -> tuple[DiceSlot, ...]:
        """The slots of the cards, in the order of the cards: the range only with the ranger's skill."""
        if self._dice_assignment is None:
            return (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE)
        return self._dice_assignment.available_slots

    def _die_rect_at(self, center: tuple[int, int]) -> Rect:
        """Return the rect of a die centered on a position (the dragged die)."""
        half = self.DICE_SIZE // 2
        return Rect(
            center[0] - half, center[1] - half, self.DICE_SIZE, self.DICE_SIZE
        )

    # --- Action buttons ------------------------------------------------------

    def _create_action_buttons(self) -> dict[type[AbcState], Button]:
        """Create the action button of each state, all at the same place."""
        width, height = self.ACTION_BUTTON_SIZE
        right_col = self._get_right_column_rect()
        shared_rect = Rect(
            right_col.right - width,
            right_col.bottom - height,
            width,
            height,
        )
        roll_dice_btn = Button(
            shared_rect,
            self.theme,
            self.i18n.getValue("game_roll_dice"),
            self._on_roll_dice,
            primary=True,
        )
        assign_dice_btn = Button(
            shared_rect,
            self.theme,
            self.i18n.getValue("game_assign_dice"),
            self._on_assign_dice,
            primary=False,
        )
        end_turn_btn = Button(
            shared_rect,
            self.theme,
            self.i18n.getValue("game_player_end_turn"),
            self._on_end_turn,
            primary=False,
        )
        return {
            StateRollDice: roll_dice_btn,
            StateAssignDice: assign_dice_btn,
            StatePlayer: end_turn_btn,
            StateMonster: roll_dice_btn,
        }

    def _create_spectator_buttons(self, area: pygame.Rect) -> list[Button]:
        """The controls of a game played by the bot, in place of the action button: pause, speed, quit."""
        driver = self.view_model.game_manager.bot_driver
        if driver is None:
            return []
        gap = self.SPECTATOR_BUTTON_GAP
        width = (area.width - 2 * gap) // 3
        rects = [pygame.Rect(area.x + i * (width + gap), area.y, width, area.height) for i in range(3)]
        pause = Button(rects[0], self.theme, self._pause_label(), self._on_bot_pause, primary=True)
        speed = Button(rects[1], self.theme, driver.speed.label, self._on_bot_speed, primary=False)
        leave = Button(rects[2], self.theme, "Exit", self.view_model.leave_bot_game, primary=False)
        return [pause, speed, leave]

    def _pause_label(self) -> str:
        driver = self.view_model.game_manager.bot_driver
        return "Play" if driver is not None and driver.paused else "Pause"

    def _on_bot_pause(self) -> None:
        """Pause or resume the bot."""
        driver = self.view_model.game_manager.bot_driver
        if driver is None:
            return
        driver.toggle_pause()
        self.spectator_buttons[0].label = self._pause_label()
        self.refresh_rects([self.spectator_buttons[0].rect])

    def _on_bot_speed(self) -> None:
        """Switch the bot between its normal and fast speed."""
        driver = self.view_model.game_manager.bot_driver
        if driver is None:
            return
        driver.toggle_speed()
        pygame.time.set_timer(BOT_STEP_READY, driver.speed.delay_ms)
        self.spectator_buttons[1].label = driver.speed.label
        self.refresh_rects([self.spectator_buttons[1].rect])

    def _create_settings_button(self) -> SettingsButton:
        """The gear in the top-right corner of the monster panel, which opens the pause popup."""
        size = self.SETTINGS_BUTTON_SIZE
        panel = self._get_monster_panel_rect()
        rect = Rect(panel.right - size - 4, panel.top + 4, size, size)
        return SettingsButton(rect, self.theme, "", self._on_settings)

    def _sync_action_buttons(self) -> None:
        """Synchronize action and rollback buttons, the gear, and the dice assignment."""
        self.settings_button.enabled = self.view_model.can_save
        self.settings_button.update_hover(self._mouse_pos)
        self._waiting_button.enabled = False

        waiting_enabled, waiting_status = self.view_model.waiting_button_state
        self._waiting_button.enabled = waiting_enabled
        if waiting_status is not None:
            self._set_waiting_button_label(self._waiting_button_label(waiting_status))

        is_assign = self.view_model.is_assign_dice_phase
        if is_assign and self._dice_assignment is None:
            self._dice_assignment = self._new_dice_assignment()
        elif not is_assign:
            self._dice_assignment = None
            self._dragged_die = None

        self.action_buttons[StateRollDice].enabled = self.view_model.can_roll_dice
        self.action_buttons[StateAssignDice].enabled = (
            is_assign
            and self._dice_animation is None
            and self._dice_assignment is not None
            and self._dice_assignment.is_complete
        )
        self.action_buttons[StatePlayer].enabled = self.view_model.can_end_turn
        self.rollback_button.enabled = self.view_model.can_rollback_last_action()
        if self.view_model.is_bot_game:
            # Le bot joue : les dés qu'il a placés ne se valident pas à la main
            self.action_buttons[StateAssignDice].enabled = False

        for button in (*set(self.action_buttons.values()), self.rollback_button):
            if button.enabled:
                button.update_hover(self._mouse_pos)

        for button in self.player_panel.buttons:
            button.enabled = self.view_model.can_use_skill and self._dice_animation is None
            button.update_hover(self._mouse_pos)

    def _set_waiting_button_label(self, label: str) -> None:
        """Store the source label separately so the waiting animation stays bounded."""
        self._waiting_button_base_label = label
        self._waiting_button.label = label

    def _waiting_button_label(self, status: WaitingButtonStatus) -> str:
        """Return the localized label for a multiplayer waiting status."""
        partner_name = self.view_model.partner_name.upper()
        if status is WaitingButtonStatus.RECONNECTING:
            return self.i18n.getValue("game_reconnecting")
        if status is WaitingButtonStatus.SPECTATING:
            return self.i18n.getValue("game_spectating")
        if status is WaitingButtonStatus.WAITING_FOR_PARTNER:
            return self.i18n.getValue("game_waiting_for_partner").format(
                partner=partner_name
            )
        if status is WaitingButtonStatus.PARTNER_TURN:
            return self.i18n.getValue("game_partner_turn").format(
                partner=partner_name
            )
        raise ValueError(f"Unknown waiting button status: {status}")

    def _new_dice_assignment(self) -> DiceAssignmentViewModel:
        """Start the assignment of the dice just rolled."""
        return self.view_model.new_dice_assignment()

    def _on_skill(self) -> None:
        """
        Roll the dice again with the skill: the dice go back to the tray and roll.
        In multiplayer, the new dice come from the server: they roll when they are received.
        """
        if self.view_model.use_skill() and not self.view_model.game_manager.is_multiplayer:
            self._dice_animation = DiceRollAnimation(self.view_model.player_dice)
            self._dice_assignment = self._new_dice_assignment()
            self._dragged_die = None
            self._sync_action_buttons()
            self.refresh_rects([
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateAssignDice].rect,
                self.rollback_button.rect,
            ])

    def _on_roll_dice(self) -> None:
        if self.view_model.roll_dice():
            self._dice_animation = DiceRollAnimation(self.view_model.player_dice)
            self._dice_assignment = self._new_dice_assignment()
            self._sync_action_buttons()
            self.refresh_rects([
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateRollDice].rect,
                self.rollback_button.rect,
                self.settings_button.rect,
            ])
        elif self.view_model.is_game_over:
            self.draw()
            self.view_model.open_game_over()

    def _on_settings(self) -> None:
        """Open the pause popup."""
        self.view_model.open_pause_menu(
            resume_view=lambda screen, manager: GameView(
                screen, manager, self.view_model.game_manager
            )
        )

    def _on_assign_dice(self) -> None:
        """Give the dice to the stats once the three are placed."""
        if self._dice_assignment is None or not self._dice_assignment.is_complete:
            return
        if self.view_model.assign_dice(self._dice_assignment):
            self._dice_assignment = None
            self._dragged_die = None
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                map_rect,
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateAssignDice].rect,
                self.rollback_button.rect,
            ])

    def _on_rollback_last_action(self) -> None:
        """Reverse the last game action and redraw the parts of the view it may change."""
        if not self.view_model.rollback_last_action():
            return

        self.changed.extend(self.map.draw_changed())
        self._cached_display_map = None
        self._cached_map_rect = None
        self._sync_action_buttons()
        _, map_rect = self._get_display_map()
        self.refresh_rects([
            map_rect,
            self._get_monster_panel_rect(),
            self._get_player_panel_rect(),
            self._get_dice_tray_panel_rect(),
            *(button.rect for button in set(self.action_buttons.values())),
            self.rollback_button.rect,
            self.settings_button.rect,
        ])

    def _on_end_turn(self) -> None:
        """End the turn of the player without freezing during monster resolution."""
        if not self.view_model.is_state_active(StatePlayer):
            return

        # Multijoueur : envoi réseau + affichage immédiat MONSTER TURN en attendant NETWORK_STATE_UPDATED
        if self.view_model.game_manager.is_multiplayer:
            self.view_model.end_turn()
            self._waiting_elapsed_ms = 0
            self._set_waiting_button_label(self.i18n.getValue("game_monster_turn"))
            self._waiting_button.enabled = True
            self.action_buttons[StatePlayer].enabled = False
            self.rollback_button.enabled = self.view_model.can_rollback_last_action()
            self.rollback_button.update_hover(self._mouse_pos)
            self.refresh_rects([self._waiting_button.rect, self.rollback_button.rect])
            return

        # Solo : résolution immédiate
        if self.view_model.end_turn():
            self.changed.extend(self.map.draw_changed())
            self._cached_display_map = None
            self._cached_map_rect = None
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                map_rect,
                self._get_monster_panel_rect(),
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StatePlayer].rect,
                self.action_buttons[StateRollDice].rect,
                self.rollback_button.rect,
                self.settings_button.rect,  # the pause menu opens again once the monsters have played
            ])
            if self.view_model.is_won:
                self.draw()
                self.view_model.open_victory()
            elif self.view_model.is_end_level:
                self.draw()
                self.view_model.open_end_level(
                    return_view=lambda s, m: GameView(s, m, self.view_model.game_manager)
                )
            elif self.view_model.is_game_over:
                self.draw()
                self.view_model.open_game_over()

    def _on_end_turn_monster(self) -> None:
        """Let the monster play; open the end of game popup if the player is dead."""
        if self.view_model.end_turn_monster():
            self.changed.extend(self.map.draw_changed())
            self._cached_display_map = None
            self._cached_map_rect = None
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                map_rect,
                self._get_monster_panel_rect(),
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateRollDice].rect,
                self.rollback_button.rect,
            ])
            if self.view_model.is_game_over:
                self.draw()
                self.view_model.open_game_over()

    # --- Drawing -------------------------------------------------------------

    def _get_asset(self, name: str) -> Surface:
        """Get an image of the AssetManager."""
        asset = AssetManager.instance().get(name)
        if asset is None:
            raise FileNotFoundError(f"Asset '{name}' was not found.")
        return asset

    def _render_die_surface(self, value: int) -> Surface:
        """Build the image of a die."""
        die = self._dice_asset.copy()
        if value:
            die.blit(self._pip_assets[value], (0, 0))
        return die

    def _draw_monster_panel(self) -> None:
        """Top-right frame: monster sprite centered above its 4 stat cards."""
        panel_rect = self._get_monster_panel_rect()
        pygame.draw.rect(self.screen, self.theme.FER_NOIR, panel_rect)

        self.screen.blit(
            self._monster_image,
            self._monster_image.get_rect(midtop=(panel_rect.centerx, panel_rect.top + 6)),
        )

        stat_font = self.theme.get_font(self.theme.GRID * 3)
        cards_start_x = panel_rect.left + 8
        cards_top = panel_rect.top + 58
        card_height = panel_rect.bottom - 8 - cards_top

        for index, stat in enumerate(self.view_model.monster_stats):
            card_rect = Rect(
                cards_start_x + index * (self.CARD_WIDTH + self.CARD_GAP),
                cards_top,
                self.CARD_WIDTH,
                card_height,
            )
            PixelFrame(
                card_rect,
                self.theme,
                fill=self.theme.CHARBON,
                border=self.theme.GRIS_BORD,
                decorative_corners=False,
            ).draw(self.screen)
            icon = self._stat_assets[stat.icon_name]
            self.screen.blit(
                icon, icon.get_rect(midtop=(card_rect.centerx, card_rect.top + 6))
            )
            monster_value = stat_font.render(
                str(stat.value), False, self.theme.OS_CLAIR
            )
            self.screen.blit(
                monster_value,
                monster_value.get_rect(midbottom=(card_rect.centerx, card_rect.bottom - 8)),
            )

    def _draw_player_dice(self) -> None:
        """Draw the horizontal dice tray below the player stats panel."""
        if not self._is_dice_tray_visible():
            return
        tray_panel = self._get_dice_tray_panel_rect()
        pygame.draw.rect(self.screen, self.theme.FER_NOIR, tray_panel)

        title = self.theme.get_font(self.theme.GRID * 2).render(
            self.i18n.getValue("game_dice"), False, self.theme.GRIS_TEXTE
        )
        self.screen.blit(title, title.get_rect(midtop=(tray_panel.centerx, tray_panel.top + 6)))

        dice_values = (
            self._dice_animation.faces
            if self._dice_animation is not None
            else self.view_model.player_dice
        )
        for index, (value, rect) in enumerate(zip(dice_values, self._get_tray_die_rects())):
            if index == self._dragged_die:
                continue
            if (
                self._dice_assignment is not None
                and self._dice_assignment.slot_of(index) is not None
            ):
                continue
            self.screen.blit(self._render_die_surface(value), rect)

    def _draw_dragged_die(self) -> None:
        if self._dragged_die is None:
            return
        value = self.view_model.player_dice[self._dragged_die]
        die_surface = self._render_die_surface(value)
        self.screen.blit(die_surface, die_surface.get_rect(center=self._drag_pos))

    # --- Grid & Events (including Drag & Drop) -------------------------------

    def _tile_rect(self, column: int, row: int) -> Rect:
        """The rectangle of a tile on the screen, the inverse of get_tile_at."""
        _, map_rect = self._get_display_map()
        cols, rows = self.view_model.grid_size
        left = map_rect.left + round(column * map_rect.width / cols)
        top = map_rect.top + round(row * map_rect.height / rows)
        right = map_rect.left + round((column + 1) * map_rect.width / cols)
        bottom = map_rect.top + round((row + 1) * map_rect.height / rows)
        return Rect(left, top, right - left, bottom - top)

    def _draw_veil(
        self,
        tiles: frozenset[tuple[int, int]],
        color: tuple[int, int, int],
        border: tuple[int, int, int] | None = None,
    ) -> None:
        """Draw a see-through veil of a color over some tiles of the map."""
        for column, row in tiles:
            rect = self._tile_rect(column, row)
            veil = Surface(rect.size, pygame.SRCALPHA)
            veil.fill((*color, self.VEIL_ALPHA))
            if border is None:
                pygame.draw.rect(veil, (*color, self.VEIL_BORDER_ALPHA), veil.get_rect(), 1)
            else:
                pygame.draw.rect(veil, (*border, 255), veil.get_rect(), self.VEIL_THICK_BORDER)
            self.screen.blit(veil, rect)

    def get_tile_at(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        """Convert a screen coordinate to grid tile coordinates (x, y), if inside the map."""
        _, map_rect = self._get_display_map()
        if not map_rect.collidepoint(pos):
            return None
        cols, rows = self.view_model.grid_size
        if cols <= 0 or rows <= 0 or map_rect.width <= 0 or map_rect.height <= 0:
            return None
        col = int((pos[0] - map_rect.left) * cols / map_rect.width)
        row = int((pos[1] - map_rect.top) * rows / map_rect.height)
        col = min(cols - 1, max(0, col))
        row = min(rows - 1, max(0, row))
        return col, row

    _get_tile_at = get_tile_at

    def _is_dice_tray_visible(self) -> bool:
        phase = self.view_model.my_dice_phase
        if phase is not None:
            return phase in {"ROLL", "ASSIGN"}
        return self.view_model.is_state_active(StateRollDice) or self.view_model.is_state_active(StateAssignDice)

    def _find_die_at(self, pos: tuple[int, int]) -> int | None:
        """Return the index of the die under pos."""
        if self._dice_assignment is None:
            return None
        for index, rect in enumerate(self._get_tray_die_rects()):
            if self._dice_assignment.slot_of(index) is None and rect.collidepoint(pos):
                return index
        for slot, rect in self._get_slot_rects().items():
            if rect.collidepoint(pos):
                return self._dice_assignment.die_in(slot)
        return None

    def handle_event(self, event: Event) -> None:
        """Handle hover, button clicks, dice drag and drop, and grid clicks."""
        if event.type == NETWORK_STATE_UPDATED:
            self._on_network_state_updated()
            return

        if event.type == BOT_STEP_READY:
            self._on_bot_step_ready()
            return

        if self.spectator_buttons:
            self._handle_spectator_event(event)
            return

        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            if self._dragged_die is not None:
                if event.pos != self._drag_start_pos:
                    self._drag_moved = True
                old_rect = self._die_rect_at(self._drag_pos)
                self._drag_pos = event.pos
                self.refresh_rects([old_rect.union(self._die_rect_at(self._drag_pos))])
                return
            changed_rects = [
                button.rect
                for button in (
                    *set(self.action_buttons.values()),
                    self.rollback_button,
                    self.settings_button,
                    *self.player_panel.buttons,
                )
                if button.enabled and button.update_hover(event.pos)
            ]
            if changed_rects:
                self.refresh_rects(changed_rects)
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._dice_assignment is not None and self._dice_animation is None:
                die_index = self._find_die_at(event.pos)
                if die_index is not None:
                    self._dragged_die = die_index
                    self._drag_pos = event.pos
                    self._drag_start_pos = event.pos
                    self._drag_moved = False
                    old_rect = self._get_tray_die_rects()[die_index]
                    self.refresh_rects([old_rect.union(self._die_rect_at(self._drag_pos))])
                    return

            for button in (
                *set(self.action_buttons.values()),
                self.rollback_button,
                self.settings_button,
                *self.player_panel.buttons,
            ):
                if button.enabled and button.click(event.pos):
                    return
            self._handle_grid_click(event.pos)
            return

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._dragged_die is not None and self._dice_assignment is not None:
            old_rect = self._die_rect_at(self._drag_pos)
            clicked = not self._drag_moved and event.pos == self._drag_start_pos
            if clicked and self._dice_assignment.slot_of(self._dragged_die) is not None:
                self._dice_assignment.unassign(self._dragged_die)
            elif clicked:
                next_slot = self._dice_assignment.first_empty_slot(self._dragged_die)
                if next_slot is not None:
                    self._dice_assignment.assign(self._dragged_die, next_slot)
            else:
                dropped_slot = next(
                    (
                        slot
                        for slot, rect in self._get_slot_rects().items()
                        if rect.collidepoint(event.pos)
                    ),
                    None,
                )
                if dropped_slot is not None:
                    self._dice_assignment.assign(self._dragged_die, dropped_slot)
                else:
                    self._dice_assignment.unassign(self._dragged_die)

            self._dragged_die = None
            self._drag_moved = False
            self._sync_action_buttons()
            self.refresh_rects([
                old_rect,
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateAssignDice].rect,
                self.rollback_button.rect,
            ])

    def _handle_spectator_event(self, event: Event) -> None:
        """In a game played by the bot, only the pause, speed and quit buttons answer."""
        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            self.refresh_rects([b.rect for b in self.spectator_buttons if b.update_hover(event.pos)])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.spectator_buttons:
                if button.click(event.pos):
                    return

    def _on_network_state_updated(self) -> None:
        """React to a state snapshot/delta pushed by the multiplayer server."""
        if self._loading is not None:
            self._loading = None
        if self.view_model.leave_if_ended():
            return
        changed, level_changed = self.view_model.sync_network_state()
        if not changed:
            # The connection was cut or is back: only the buttons change (RECONNECTING).
            self._sync_action_buttons()
            self.refresh()
            return

        if level_changed:
            self._monster_image = pygame.transform.scale(
                self._get_asset(self.view_model.monster_name.lower()), (48, 48)
            )
            self.changed.clear()
            self.map = MapSurface(
                self.view_model.current_map,
                self.view_model.level,
                self.changed,
                self.view_model.player_index,
            )
            self._cached_display_map = None
            self._cached_map_rect = None

        current_dice = tuple(self.view_model.player_dice)
        if current_dice != self._last_rolled_dice:
            self._last_rolled_dice = current_dice
            if any(d > 0 for d in current_dice):
                self._dice_animation = DiceRollAnimation(current_dice)
                self._dice_assignment = self._new_dice_assignment()

        self._sync_action_buttons()
        self.changed.extend(self.map.draw_changed())
        self.refresh()

        if self.view_model.is_won:
            self.draw()
            self.view_model.open_victory()
        elif self.view_model.should_open_end_level:
            self.draw()
            self.view_model.open_end_level(
                return_view=lambda s, m: GameView(s, m, self.view_model.game_manager)
            )
        elif self.view_model.is_game_over:
            self.draw()
            self.view_model.open_game_over()

    def _handle_grid_click(self, pos: tuple[int, int]) -> bool:
        """Select the attack or move on the clicked tile during the turn of the player."""
        if not self.view_model.is_state_active(StatePlayer):
            return False
        tile = self.get_tile_at(pos)
        if tile is None:
            return False
        if self.view_model.on_grid_click(tile[0], tile[1]):
            self.changed.extend(self.map.draw_changed())
            self._cached_display_map = None
            self._cached_map_rect = None
            _, map_rect = self._get_display_map()
            self._sync_action_buttons()
            self.refresh_rects([
                map_rect,
                self._get_monster_panel_rect(),
                self._get_player_panel_rect(),
                self.action_buttons[StatePlayer].rect,
                self.rollback_button.rect,
            ])
            return True
        return False

    handle_grid_click = _handle_grid_click
