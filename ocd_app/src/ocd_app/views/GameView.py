"""The game screen: the map on the left, the monster, the player and the dice on the right."""

from pathlib import Path

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.components.PlayerPanelFactory import PlayerPanelFactory
from ocd_app.components.SettingsButton import SettingsButton
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Config import Config
from ocd_app.services.IGameManagerService import IGameManagerService
from ocd_app.services.Themes import Theme
from ocd_app.surfaces.MapSurface import MapSurface
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel
from ocd_app.views.AbcView import AbcView
from ocd_app.views.EndGameView import EndGameView
from ocd_app.views.EndLvlView import EndLevelView
from ocd_app.views.PauseMenuView import PauseMenuView
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from pygame import Surface
from pygame.event import Event


class GameView(AbcView):
    """
    The game screen: the map on the left, the monster, the player and the dice on the right.

    A turn goes through its states with one action button: roll the dice, drag each die
    to a stat (move, attack, defense), play on the grid, then let the monster play.
    Before the dice are assigned, the skill button rolls them again (witch, barbarian),
    and a ranger can drop a die on the range instead of the move.
    The gear opens the pause menu, only before the dice are rolled.

    Attributes:
        MAP_TOP, SCREEN_MARGIN, RIGHT_PANEL_WIDTH, CARD_WIDTH, CARD_GAP, MONSTER_PANEL_HEIGHT,
        PLAYER_PANEL_HEIGHT, DICE_SIZE (int): The layout, in pixels.
        ACTION_BUTTON_SIZE (tuple[int, int]): The size of the action button.
        SETTINGS_BUTTON_SIZE (int): The size of the gear button.
        view_model (GameViewModel): The game and its actions.
        theme (Theme): The graphic charter.
        map (MapSurface): The surface of the map, before scaling.
        changed (list[pygame.Rect]): The regions of the map changed by the entities.
        action_buttons (dict[type[AbcState], Button]): The action button of each state.
        settings_button (SettingsButton): Opens the pause menu.
        player_panel (PlayerPanel): The stats of the player, and the buttons of their character (the skill).

    Methods:
        update(self, dt_ms: int) -> None:
            Move the dice roll animation forward.
        resize(self, screen: Surface) -> bool:
            Lay out again on a screen of another shape, keeping the game.
        draw(self) -> None:
            Draw the whole screen.
        get_tile_at(self, pos: tuple[int, int]) -> tuple[int, int] | None:
            Get the tile under a screen position.
        handle_event(self, event: Event) -> None:
            Handle the buttons, the drag and drop of the dice and the clicks on the grid.
    """

    MAP_TOP = 16
    SCREEN_MARGIN = 16
    RIGHT_PANEL_WIDTH = 288
    CARD_WIDTH = 64
    CARD_GAP = 5
    MONSTER_PANEL_HEIGHT = 148
    PLAYER_PANEL_HEIGHT = 152
    DICE_SIZE = 44
    ACTION_BUTTON_SIZE = (240, 48)
    SKILL_BUTTON_WIDTH = 56
    SETTINGS_BUTTON_SIZE = 32
    VEIL_ALPHA = 90  # opacity of the veils over the tiles (move zone, monsters in range)
    VEIL_BORDER_ALPHA = 200
    VEIL_THICK_BORDER = 4  # frame of the monsters in range, which are red like their veil
    PARTNER_PANEL_HEIGHT = 124

    def __init__(
        self,
        screen: Surface,
        navigation_manager: NavigationManager,
        game_manager: IGameManagerService,
    ) -> None:
        """
        Create the screen: load the images, build the map surface and the buttons, then draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
            game_manager (IGameManagerService): The game played.
        """
        self.screen = screen
        # Last mouse position on the canvas: pygame.mouse gives window pixels, wrong once stretched.
        self._mouse_pos: tuple[int, int] = (-1, -1)
        self.view_model = GameViewModel(game_manager, navigation_manager=navigation_manager)
        if hasattr(game_manager, "player_index"):
            self.view_model.player_index = game_manager.player_index
            self.view_model.player = self.view_model.current_map.players[game_manager.player_index]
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
        self._dice_animation: DiceRollAnimation | None = None
        self._dice_assignment: DiceAssignmentViewModel | None = None
        self._dragged_die: int | None = None
        self._drag_pos: tuple[int, int] = (0, 0)

        self.changed: list[pygame.Rect] = []
        self.map = MapSurface(
            self.view_model.current_map,
            self.view_model.level,
            self.changed,
        )
        self._layout()
        self._last_rolled_dice: tuple[int, ...] = tuple(self.view_model.player_dice)
        super().__init__(screen, navigation_manager)

    def _layout(self) -> None:
        """Place what depends on the size of the screen: the buttons, the background and the map."""
        self.action_buttons = self._create_action_buttons()
        width, height = self.ACTION_BUTTON_SIZE
        right_col = self._get_right_column_rect()
        shared_rect = pygame.Rect(
            right_col.right - width,
            right_col.bottom - height,
            width,
            height,
        )
        self._waiting_button = Button(shared_rect, self.theme, "WAITING...", lambda: None, primary=False)
        self._waiting_button.enabled = False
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
        self._cached_map_rect: pygame.Rect | None = None

    def resize(self, screen: Surface) -> bool:
        """
        Lay out again on a screen of another shape, keeping the game, the dice animation,
        the dice being assigned and the map (its tiles do not change).

        Args:
            screen (Surface): The new surface on which the view is displayed.

        Returns:
            bool: True, the view adapted itself.
        """
        self.screen = screen
        self._layout()
        self.refresh()
        return True

    def update(self, dt_ms: int) -> None:
        """
        Advance the dice roll animation and redraw when dice faces or network state change.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        # 1. Réagit aux mises à jour reçues du serveur en multijoueur
        gm = self.view_model.game_manager
        if hasattr(gm, "consume_dirty") and gm.consume_dirty():
            new_level = gm.board().current_map_index
            if new_level is not None and new_level != self.view_model.level:
                self.view_model.level = new_level
                self.view_model.current_map = gm.board().current_map
                if self.view_model.current_map.monsters:
                    self.view_model.monster = self.view_model.current_map.monsters[0]
                    self._monster_image = pygame.transform.scale(
                        self._get_asset(self.view_model.monster_name.lower()), (48, 48)
                    )
                self.view_model.player = self.view_model.current_map.players[self.view_model.player_index]
                self.changed.clear()
                self.map = MapSurface(
                    self.view_model.current_map,
                    self.view_model.level,
                    self.changed,
                )
                self._cached_display_map = None
                self._cached_map_rect = None

            # Démarre l'animation de lancer dès que les nouvelles valeurs des dés arrivent du serveur
            current_dice = tuple(self.view_model.player_dice)
            if current_dice != self._last_rolled_dice:
                self._last_rolled_dice = current_dice
                if any(d > 0 for d in current_dice):
                    self._dice_animation = DiceRollAnimation(current_dice)
                    self._dice_assignment = DiceAssignmentViewModel(current_dice)

            self._sync_action_buttons()
            self.changed.extend(self.map.draw_changed())
            self.refresh()

            # Ouverture réactive des popups de fin de niveau / victoire / défaite en multijoueur
            if self.view_model.is_won:
                self.draw()
                self.view_model.open_victory()
                return
            if self.view_model.is_end_level:
                self.draw()
                current_hp, max_hp = self.view_model.player_hp
                end_lvl_vm = EndLvlViewModel(
                    current_hp=current_hp,
                    max_hp=max_hp,
                    base_stats=self.view_model.player_base_stats,
                    on_heal=self.view_model.heal_player,
                    on_upgrade_stat=self.view_model.upgrade_player_stat,
                )
                self.navigation_manager.goto(
                    lambda screen, manager: EndLevelView(
                        screen=screen,
                        navigation_manager=manager,
                        view_model=end_lvl_vm,
                        return_view=lambda s, m: GameView(
                            s, m, self.view_model.game_manager, replay_view=self._replay_view
                        ),
                    )
                )
                return
            if self.view_model.is_game_over:
                self.draw()
                self.navigation_manager.goto(
                    lambda screen, manager: EndGameView(
                        screen,
                        manager,
                        won=False,
                        level=self.view_model.level,
                        replay_view=self._replay_view,
                    )
                )
                return

        # 2. Animation des dés existante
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
                *(button.rect for button in self.player_panel.buttons),
            ])
        elif changed_dice:
            self.refresh_rects([tray_rects[i] for i in changed_dice])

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
        )
        self._draw_player_dice()
        for button in self.action_buttons.values():
            if button.enabled:
                button.draw(self.screen)
        if self.view_model.is_state_active(StateAssignDice):
            self.player_panel.draw_buttons(self.screen)
        if self._waiting_button.enabled:
            self._waiting_button.draw(self.screen)
        self.settings_button.draw(self.screen)
        self._draw_dragged_die()
        self._draw_partner_panel()

    # --- Layout & Rect helpers -----------------------------------------------

    def _get_display_map(self) -> tuple[Surface, pygame.Rect]:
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
            self._cached_display_map = (
                self.map
                if size == self.map.get_size()
                else pygame.transform.scale(self.map, size)
            )
            self._cached_map_rect = self._cached_display_map.get_rect(
                topleft=(self.SCREEN_MARGIN, self.MAP_TOP)
            )
        return self._cached_display_map, self._cached_map_rect

    def _get_partner_panel_rect(self) -> pygame.Rect:
        _, map_rect = self._get_display_map()
        available_width = (
            self.screen.get_width()
            - 2 * self.SCREEN_MARGIN
            - self.RIGHT_PANEL_WIDTH
            - self.theme.GRID
        )
        return pygame.Rect(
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

        # 1. Nom du partenaire uniquement (sans PV)
        header_surf = title_font.render(self.view_model.partner_name, True, self.theme.CUIVRE_TEXTE)
        self.screen.blit(header_surf, (panel_rect.left + 12, panel_rect.top + 8))

        # 2. Ligne des 4 stats (icône + valeur)
        stats = self.view_model.partner_stats
        col_width = (panel_rect.width - 24) // max(1, len(stats))
        stat_y = panel_rect.top + 38
        for idx, (_, val, icon_name) in enumerate(stats):
            x = panel_rect.left + 12 + idx * col_width
            icon = self._stat_assets[icon_name]
            self.screen.blit(icon, (x, stat_y))
            val_surf = stat_font.render(str(val), True, self.theme.OS_CLAIR)
            self.screen.blit(val_surf, (x + 28, stat_y + 2))

        # 3. Ligne des 3 dés en dessous des stats
        mini_die_size = 32
        dice_values = self.view_model.partner_dice
        dice_y = panel_rect.top + 76
        dice_x = panel_rect.left + 12

        dice_label = title_font.render("DICE:", True, self.theme.GRIS_TEXTE)
        self.screen.blit(dice_label, (dice_x, dice_y + 6))
        dice_x += dice_label.get_width() + 12

        for i, val in enumerate(dice_values):
            die_surf = pygame.transform.scale(self._render_die_surface(val), (mini_die_size, mini_die_size))
            self.screen.blit(die_surf, (dice_x + i * (mini_die_size + 10), dice_y))

    def _get_right_column_rect(self) -> pygame.Rect:
        return pygame.Rect(
            self.screen.get_width() - self.SCREEN_MARGIN - self.RIGHT_PANEL_WIDTH,
            self.MAP_TOP,
            self.RIGHT_PANEL_WIDTH,
            self.screen.get_height() - 2 * self.SCREEN_MARGIN,
        )

    def _get_monster_panel_rect(self) -> pygame.Rect:
        right_col = self._get_right_column_rect()
        return pygame.Rect(
            right_col.left,
            right_col.top,
            right_col.width,
            self.MONSTER_PANEL_HEIGHT,
        )

    def _get_player_panel_rect(self) -> pygame.Rect:
        monster_panel = self._get_monster_panel_rect()
        return pygame.Rect(
            monster_panel.left,
            monster_panel.bottom + self.theme.GRID,
            monster_panel.width,
            self.PLAYER_PANEL_HEIGHT,
        )

    def _get_dice_tray_panel_rect(self) -> pygame.Rect:
        player_panel = self._get_player_panel_rect()
        return pygame.Rect(
            player_panel.left,
            player_panel.bottom + self.theme.GRID,
            player_panel.width,
            self.DICE_SIZE + 32,
        )

    def _get_slot_rects(self) -> dict[DiceSlot, pygame.Rect]:
        """Return the drop rectangles of the slots shown, each inside its player card."""
        return self.player_panel.slot_rects(self._slot_order())

    def _get_tray_die_rects(self) -> list[pygame.Rect]:
        """Return the screen rectangles of the 3 dice aligned horizontally on the right."""
        tray_panel = self._get_dice_tray_panel_rect()
        count = len(self.view_model.player_dice)
        gap = 8  # tight enough to leave room for the skill button on the right
        total_width = count * self.DICE_SIZE + max(0, count - 1) * gap
        start_x = tray_panel.centerx - total_width // 2
        y = tray_panel.top + 24
        return [
            pygame.Rect(
                start_x + index * (self.DICE_SIZE + gap),
                y,
                self.DICE_SIZE,
                self.DICE_SIZE,
            )
            for index in range(count)
        ]

    def _get_skill_button_rect(self) -> pygame.Rect:
        """Return the skill button, on the right of the dice in the tray."""
        tray_panel = self._get_dice_tray_panel_rect()
        return pygame.Rect(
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

    def _die_rect_at(self, center: tuple[int, int]) -> pygame.Rect:
        """
        Return the rect of a die centered on a position (the dragged die).

        Args:
            center (tuple[int, int]): The center of the die.
        """
        half = self.DICE_SIZE // 2
        return pygame.Rect(
            center[0] - half, center[1] - half, self.DICE_SIZE, self.DICE_SIZE
        )

    # --- Action buttons ------------------------------------------------------

    def _create_action_buttons(self) -> dict[type[AbcState], Button]:
        """Create the action button of each state, all at the same place (only the active one is shown)."""
        width, height = self.ACTION_BUTTON_SIZE
        right_col = self._get_right_column_rect()
        shared_rect = pygame.Rect(
            right_col.right - width,
            right_col.bottom - height,
            width,
            height,
        )
        state_buttons: dict[type[AbcState], Button] = {}
        button_configs = (
            (StateRollDice, "Roll Dice", True, self._on_roll_dice),
            (StateAssignDice, "Assign Dice", False, self._on_assign_dice),
            (StatePlayer, "Player End Turn", False, self._on_end_turn),
            (StateMonster, "Monster End Turn", False, self._on_end_turn_monster),
        )
        for state_type, label, primary, callback in button_configs:
            state_buttons[state_type] = Button(
                shared_rect,
                self.theme,
                label,
                callback,
                primary=primary,
            )
        return state_buttons

    def _create_settings_button(self) -> SettingsButton:
        """The gear in the top-right corner of the monster panel, which opens the pause popup."""
        size = self.SETTINGS_BUTTON_SIZE
        panel = self._get_monster_panel_rect()
        rect = pygame.Rect(panel.right - size - 4, panel.top + 4, size, size)
        return SettingsButton(rect, self.theme, "", self._on_settings)

    def _sync_action_buttons(self) -> None:
        """Enable the button of the current state and the gear, and start or end the dice assignment."""
        self.settings_button.enabled = self.view_model.can_save
        self.settings_button.update_hover(self._mouse_pos)
        self._waiting_button.enabled = False

        partner_name = self.view_model.partner_name.upper()
        phase = self.view_model.my_dice_phase

        # --- 1. Phase de dés en multijoueur (ROLL / ASSIGN / WAITING) ---
        if phase is not None:
            is_roll = phase == "ROLL"
            is_assign = phase == "ASSIGN"

            if is_assign and self._dice_assignment is None:
                self._dice_assignment = self._new_dice_assignment()
            elif not is_assign:
                self._dice_assignment = None
                self._dragged_die = None

            for state_type, button in self.action_buttons.items():
                if state_type is StateRollDice:
                    button.enabled = is_roll
                elif state_type is StateAssignDice:
                    button.enabled = (
                        is_assign
                        and self._dice_animation is None
                        and self._dice_assignment is not None
                        and self._dice_assignment.is_complete
                    )
                else:
                    button.enabled = False
                if button.enabled:
                    button.update_hover(self._mouse_pos)

            # Si le joueur local a fini (ROLL fait en attente du roll partenaire, ou ASSIGN fait)
            if phase == "WAITING" or (
                phase == "ASSIGN"
                and self.view_model.is_state_active(StateRollDice)
                and self.view_model.player_index in getattr(self.view_model.game_manager, "rolled_players", [])
                
            ):
                self._waiting_button.label = f"WAITING {partner_name}"
                self._waiting_button.enabled = True

            # Pendant le tour d'action du partenaire (StatePlayer) : affiche "<PARTNER> TURN"
            if self.view_model.is_state_active(StatePlayer) and not self.view_model.is_my_action_turn():
                self._waiting_button.label = f"{partner_name} TURN"
                self._waiting_button.enabled = True
            return

        # --- 2. Mode Solo ou Phases d'action (StatePlayer / StateMonster) ---
        is_assign_state = self.view_model.is_state_active(StateAssignDice)
        if is_assign_state and self._dice_assignment is None:
            self._dice_assignment = self._new_dice_assignment()
        elif not is_assign_state:
            self._dice_assignment = None
            self._dragged_die = None

        for state_type, button in self.action_buttons.items():
            active = self.view_model.is_state_active(state_type)
            if state_type is StatePlayer:
                active = active and self.view_model.is_my_action_turn()
            elif state_type is StateAssignDice:
                active = (
                    active
                    and self._dice_animation is None
                    and self._dice_assignment is not None
                    and self._dice_assignment.is_complete
                )
            button.enabled = active
            if button.enabled:
                button.update_hover(self._mouse_pos)

        for button in self.player_panel.buttons:
            button.enabled = self.view_model.can_use_skill and self._dice_animation is None
            button.update_hover(self._mouse_pos)

        # Pendant le tour d'action du partenaire, affiche "WAITING <PARTNER>"
        if self.view_model.is_state_active(StatePlayer) and not self.view_model.is_my_action_turn():
            self._waiting_button.label = f"{partner_name} TURN"
            self._waiting_button.enabled = True
        
    def _new_dice_assignment(self) -> DiceAssignmentViewModel:
        """Start the assignment of the dice just rolled, the one of the character of the player."""
        return self.view_model.new_dice_assignment()

    def _on_skill(self) -> None:
        """Roll the dice again with the skill: the dice go back to the tray and roll."""
        if self.view_model.use_skill():
            self._dice_animation = DiceRollAnimation(self.view_model.player_dice)
            self._dice_assignment = self._new_dice_assignment()
            self._dragged_die = None
            self._sync_action_buttons()
            self.refresh_rects([
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateAssignDice].rect,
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
                self.settings_button.rect,
            ])

    def _on_settings(self) -> None:
        """Open the pause popup: the game is only paused (and saved) before the dice are rolled."""
        if not self.view_model.can_save:
            return
        game_manager = self.view_model.game_manager
        pause_menu = PauseMenuViewModel(
            self.navigation_manager,
            on_save=lambda: self.view_model.save_game(Path(Config.SAVED_GAME_FOLDER)),
            resume_view=lambda screen, manager: GameView(screen, manager, game_manager),
        )
        self.navigation_manager.goto(
            lambda screen, manager: PauseMenuView(screen, manager, pause_menu)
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
                map_rect,  # the move zone appears
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateAssignDice].rect,
            ])

    def _on_end_turn(self) -> None:
        """End the turn of the player; open the victory popup after the last level, the end of level popup otherwise."""
        if self.view_model.end_turn():
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                map_rect,
                self._get_monster_panel_rect(),
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StatePlayer].rect,
            ])
            if self.view_model.is_won:
                self.draw()  # the background of the popup
                self.view_model.open_victory()
            elif self.view_model.is_end_level:
                self.draw()
                current_hp, max_hp = self.view_model.player_hp
                end_lvl_vm = EndLvlViewModel(
                    current_hp=current_hp,
                    max_hp=max_hp,
                    base_stats=self.view_model.player_base_stats,
                    on_heal=self.view_model.heal_player,
                    on_upgrade_stat=self.view_model.upgrade_player_stat,
                )
                self.navigation_manager.goto(
                    lambda screen, manager: EndLevelView(
                        screen=screen,
                        navigation_manager=manager,
                        view_model=end_lvl_vm,
                        return_view=lambda s, m: GameView(s, m, self.view_model.game_manager),
                    )
                )

    def _on_end_turn_monster(self) -> None:
        """Let the monster play; open the end of game popup if the player is dead."""
        if self.view_model.end_turn_monster():
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                map_rect,
                self._get_monster_panel_rect(),
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateMonster].rect,
            ])
            if self.view_model.is_game_over:
                self.draw()
                self.navigation_manager.goto(
                    lambda screen, manager: EndGameView(
                        screen,
                        manager,
                        won=False,
                        level=self.view_model.level,
                    )
                )

    # --- Drawing -------------------------------------------------------------

    def _get_asset(self, name: str) -> Surface:
        """
        Get an image of the AssetManager.

        Args:
            name (str): The name of the image.

        Raises:
            FileNotFoundError: If there is no such image.
        """
        asset = AssetManager.instance().get(name)
        if asset is None:
            raise FileNotFoundError(f"Asset '{name}' was not found.")
        return asset

    def _render_die_surface(self, value: int) -> Surface:
        """
        Build the image of a die.

        Args:
            value (int): The value of the die, 0 for a die without pips.
        """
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
            card_rect = pygame.Rect(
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
            "DICE", False, self.theme.GRIS_TEXTE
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

    def _tile_rect(self, column: int, row: int) -> pygame.Rect:
        """The rectangle of a tile on the screen, the inverse of get_tile_at."""
        _, map_rect = self._get_display_map()
        cols, rows = self.view_model.grid_size
        left = map_rect.left + round(column * map_rect.width / cols)
        top = map_rect.top + round(row * map_rect.height / rows)
        right = map_rect.left + round((column + 1) * map_rect.width / cols)
        bottom = map_rect.top + round((row + 1) * map_rect.height / rows)
        return pygame.Rect(left, top, right - left, bottom - top)

    def _draw_veil(
        self,
        tiles: frozenset[tuple[int, int]],
        color: tuple[int, int, int],
        border: tuple[int, int, int] | None = None,
    ) -> None:
        """
        Draw a see-through veil of a color over some tiles of the map.

        Args:
            tiles (frozenset[tuple[int, int]]): The (column, row) of the tiles.
            color (tuple[int, int, int]): The color of the veil.
            border (tuple[int, int, int] | None): A thick frame to see the tile even when the veil
                is the color of what it covers (a red monster), None for a thin frame of the veil color.
        """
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
        """Return the index of the die under pos (either in the horizontal tray or in a stat slot)."""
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
        """
        Handle the hover and the clicks of the buttons, the drag and drop of the dice and the clicks on the grid.

        Args:
            event (Event): The Pygame event to process.
        """
        if event.type == pygame.MOUSEMOTION:
            self._mouse_pos = event.pos
            if self._dragged_die is not None:
                old_rect = self._die_rect_at(self._drag_pos)
                self._drag_pos = event.pos
                self.refresh_rects([old_rect.union(self._die_rect_at(self._drag_pos))])
                return
            changed_rects = [
                button.rect
                for button in (*self.action_buttons.values(), self.settings_button, *self.player_panel.buttons)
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
                    self.refresh_rects([self._die_rect_at(self._drag_pos)])
                    return

            for button in (*self.action_buttons.values(), self.settings_button, *self.player_panel.buttons):
                if button.enabled and button.click(event.pos):
                    return
            self._handle_grid_click(event.pos)
            return

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._dragged_die is not None and self._dice_assignment is not None:
            old_rect = self._die_rect_at(self._drag_pos)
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
            self._sync_action_buttons()
            self.refresh_rects([
                old_rect,
                self._get_player_panel_rect(),
                self._get_dice_tray_panel_rect(),
                self.action_buttons[StateAssignDice].rect,
            ])

    def _handle_grid_click(self, pos: tuple[int, int]) -> bool:
        """
        Select the attack, attack or move on the clicked tile, during the turn of the player.

        Args:
            pos (tuple[int, int]): The position of the click on the screen.

        Returns:
            bool: True if something changed.
        """
        if not self.view_model.is_state_active(StatePlayer):
            return False
        tile = self.get_tile_at(pos)
        if tile is None:
            return False
        if self.view_model.on_grid_click(tile[0], tile[1]):
            _, map_rect = self._get_display_map()
            self._sync_action_buttons()
            self.refresh_rects([
                map_rect,
                self._get_monster_panel_rect(),
                self._get_player_panel_rect(),
                self.action_buttons[StatePlayer].rect,
                self.action_buttons[StateMonster].rect,
            ])
            return True
        return False

    handle_grid_click = _handle_grid_click