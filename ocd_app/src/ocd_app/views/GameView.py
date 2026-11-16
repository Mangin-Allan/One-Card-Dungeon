import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.AbcGameManagerService import AbcGameManagerService
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from ocd_app.surfaces.MapSurface import MapSurface
from ocd_app.view_models.DiceAssignmentViewModel import (
    DiceAssignmentViewModel,
    DiceSlot,
)
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_app.views.AbcView import AbcView
from ocd_app.views.EndGameView import EndGameView
from ocd_app.views.EndLvlView import EndLevelView
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from pygame import Surface
from pygame.event import Event


class GameView(AbcView):
    MAP_TOP = 16
    MONSTER_PANEL_HEIGHT = 112
    SIDE_PANEL_WIDTH = 160
    SCREEN_MARGIN = 16
    DICE_SIZE = 48
    ACTION_BUTTON_SIZE = (144, 48)

    def __init__(
        self,
        screen: Surface,
        navigation_manager: NavigationManager,
        game_manager: AbcGameManagerService,
    ) -> None:
        self.screen = screen
        self.view_model = GameViewModel(game_manager)
        self.theme: Theme = navigation_manager.theme
        self._monster_image = pygame.transform.scale(
            self._get_asset(self.view_model.monster_name.lower()), (64, 64)
        )
        self._stat_assets = {
            stat.icon_name: pygame.transform.scale(
                self._get_asset(stat.icon_name), (32, 32)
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
        self.action_buttons = self._create_action_buttons()
        self._sync_action_buttons()

        self._background = Surface(screen.get_size())
        self._background.fill(self.theme.CHARBON)
        PixelFrame(self._background.get_rect(), self.theme).draw(self._background)
        self._cached_display_map: Surface | None = None
        self._cached_map_rect: pygame.Rect | None = None

        super().__init__(screen, navigation_manager)

    def update(self, dt_ms: int) -> None:
        """Advance the dice roll animation and redraw when dice faces change."""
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
            ])
        elif changed_dice:
            self.refresh_rects([tray_rects[i] for i in changed_dice])

    def draw(self) -> None:
        self.screen.blit(self._background, (0, 0))
        map_surface, map_rect = self._get_display_map()
        self.screen.blit(map_surface, map_rect)
        self._draw_monster_panel(map_rect)
        self._draw_player_dice()
        for button in self.action_buttons.values():
            if button.enabled:
                button.draw(self.screen)
        self._draw_dragged_die()

    # --- Layout & Rect helpers -----------------------------------------------

    def _get_display_map(self) -> tuple[Surface, pygame.Rect]:
        """Return a reduced map surface leaving space for the bottom panel and right dice column."""
        if self.changed or self._cached_display_map is None or self._cached_map_rect is None:
            self.map.draw_changed()
            self.changed.clear()

            available_height = (
                self.screen.get_height()
                - self.MAP_TOP
                - self.theme.GRID
                - self.MONSTER_PANEL_HEIGHT
                - self.SCREEN_MARGIN
            )
            available_width = (
                self.screen.get_width()
                - 2 * self.SCREEN_MARGIN
                - self.SIDE_PANEL_WIDTH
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

    def _get_monster_panel_rect(self, map_rect: pygame.Rect) -> pygame.Rect:
        return pygame.Rect(
            self.SCREEN_MARGIN,
            map_rect.bottom + self.theme.GRID,
            self.screen.get_width()
            - 2 * self.SCREEN_MARGIN
            - self.SIDE_PANEL_WIDTH
            - self.theme.GRID,
            self.MONSTER_PANEL_HEIGHT,
        )

    def _get_slot_rects(self, map_rect: pygame.Rect) -> dict[DiceSlot, pygame.Rect]:
        """Return the drop rectangles for Move, Attack, and Defense inside the stat cards."""
        panel_rect = self._get_monster_panel_rect(map_rect)
        slots = (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE)
        slot_rects: dict[DiceSlot, pygame.Rect] = {}
        for index, slot in enumerate(slots):
            card_left = panel_rect.left + 88 + index * 96
            card_bottom = panel_rect.top + 8 + 104
            slot_rects[slot] = pygame.Rect(
                card_left + (88 - self.DICE_SIZE) // 2,
                card_bottom - self.DICE_SIZE - 4,
                self.DICE_SIZE,
                self.DICE_SIZE,
            )
        return slot_rects

    def _get_tray_die_rects(self) -> list[pygame.Rect]:
        """Return the screen rectangles of the 3 dice stacked vertically on the right."""
        side_x = (
            self.screen.get_width()
            - self.SCREEN_MARGIN
            - (self.SIDE_PANEL_WIDTH + self.DICE_SIZE) // 2
        )
        start_y = self.MAP_TOP + 40
        gap = 12
        return [
            pygame.Rect(
                side_x,
                start_y + index * (self.DICE_SIZE + gap),
                self.DICE_SIZE,
                self.DICE_SIZE,
            )
            for index in range(len(self.view_model.player_dice))
        ]

    def _die_rect_at(self, center: tuple[int, int]) -> pygame.Rect:
        half = self.DICE_SIZE // 2
        return pygame.Rect(
            center[0] - half, center[1] - half, self.DICE_SIZE, self.DICE_SIZE
        )

    # --- Action buttons ------------------------------------------------------

    def _create_action_buttons(self) -> dict[type[AbcState], Button]:
        width, height = self.ACTION_BUTTON_SIZE
        shared_rect = pygame.Rect(
            self.screen.get_width() - self.SCREEN_MARGIN - width,
            self.screen.get_height() - self.SCREEN_MARGIN - height,
            width,
            height,
        )
        state_buttons: dict[type[AbcState], Button] = {}
        button_configs = (
            (StateRollDice, "Roll Dice", True, self._on_roll_dice),
            (StateAssignDice, "Assign Dice", False, self._on_assign_dice),
            (StatePlayer, "End Turn", False, self._on_end_turn),
            (StateMonster, "End Turn", False, self._on_end_turn_monster),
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

    def _sync_action_buttons(self) -> None:
        mouse_pos = pygame.mouse.get_pos()
        is_assign_state = self.view_model.is_state_active(StateAssignDice)

        if is_assign_state and self._dice_assignment is None:
            self._dice_assignment = DiceAssignmentViewModel(self.view_model.player_dice)
        elif not is_assign_state:
            self._dice_assignment = None
            self._dragged_die = None

        for state_type, button in self.action_buttons.items():
            active = self.view_model.is_state_active(state_type)
            if state_type is StateAssignDice:
                active = (
                    active
                    and self._dice_animation is None
                    and self._dice_assignment is not None
                    and self._dice_assignment.is_complete
                )
            button.enabled = active
            if button.enabled:
                button.update_hover(mouse_pos)

    def _on_roll_dice(self) -> None:
        if self.view_model.roll_dice():
            self._dice_animation = DiceRollAnimation(self.view_model.player_dice)
            self._dice_assignment = DiceAssignmentViewModel(self.view_model.player_dice)
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                self._get_monster_panel_rect(map_rect),
                *self._get_tray_die_rects(),
                self.action_buttons[StateRollDice].rect,
            ])

    def _on_assign_dice(self) -> None:
        if self._dice_assignment is None or not self._dice_assignment.is_complete:
            return
        if self.view_model.assign_dice(self._dice_assignment.to_indices()):
            self._dice_assignment = None
            self._dragged_die = None
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                self._get_monster_panel_rect(map_rect),
                *self._get_tray_die_rects(),
                self.action_buttons[StateAssignDice].rect,
            ])

    def _on_end_turn(self) -> None:
        if self.view_model.end_turn():
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                map_rect,
                self._get_monster_panel_rect(map_rect),
                *self._get_tray_die_rects(),
                self.action_buttons[StatePlayer].rect,
            ])
            if self.view_model.is_end_level:
                self.draw()
                current_hp, max_hp = self.view_model.player_hp
                self.navigation_manager.goto(
                    lambda screen, manager: EndLevelView(
                        screen=screen,
                        navigation_manager=manager,
                        current_hp=current_hp,
                        max_hp=max_hp,
                        base_stats=self.view_model.player_base_stats,
                        on_heal=self.view_model.heal_player,
                        on_upgrade_stat=self.view_model.upgrade_player_stat,
                        return_view=lambda s, m: GameView(
                            s, m, self.view_model.game_manager)
                        ),
                    )
                

    def _on_end_turn_monster(self) -> None:
        if self.view_model.end_turn_monster():
            self._sync_action_buttons()
            _, map_rect = self._get_display_map()
            self.refresh_rects([
                map_rect,
                self._get_monster_panel_rect(map_rect),
                *self._get_tray_die_rects(),
                self.action_buttons[StateMonster].rect,
            ])
            if self.view_model.is_game_over:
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
        asset = AssetManager.instance().get(name)
        if asset is None:
            raise FileNotFoundError(f"Asset '{name}' was not found.")
        return asset

    def _render_die_surface(self, value: int) -> Surface:
        die = self._dice_asset.copy()
        if value:
            die.blit(self._pip_assets[value], (0, 0))
        return die

    def _draw_monster_panel(self, map_rect: pygame.Rect) -> None:
        panel_rect = self._get_monster_panel_rect(map_rect)
        pygame.draw.rect(self.screen, self.theme.FER_NOIR, panel_rect)

        self.screen.blit(self._monster_image, (panel_rect.left + 8, panel_rect.top + 12))

        stat_font = self.theme.get_font(self.theme.GRID * 3)
        slot_rects = self._get_slot_rects(map_rect)
        slot_order = (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE)

        for index, stat in enumerate(self.view_model.monster_stats):
            card_rect = pygame.Rect(
                panel_rect.left + 88 + index * 96,
                panel_rect.top + 8,
                88,
                104,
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
                str(stat.value), True, self.theme.OS_CLAIR
            )
            self.screen.blit(
                monster_value,
                monster_value.get_rect(midtop=(card_rect.centerx, card_rect.top + 45)),
            )

            # During dice assignment, show drop slots on Move, Attack, and Defense cards
            if self._dice_assignment is not None and index < len(slot_order):
                slot = slot_order[index]
                slot_rect = slot_rects[slot]
                pygame.draw.rect(
                    self.screen, self.theme.GRIS_BORD, slot_rect, width=2, border_radius=4
                )
                assigned_die = self._dice_assignment.die_in(slot)
                if assigned_die is not None and assigned_die != self._dragged_die:
                    die_value = self.view_model.player_dice[assigned_die]
                    self.screen.blit(self._render_die_surface(die_value), slot_rect)
            else:
                player_value = stat_font.render(
                    str(self.view_model.player_stats[index]),
                    True,
                    self.theme.OS_CLAIR,
                )
                self.screen.blit(
                    player_value,
                    player_value.get_rect(midbottom=(card_rect.centerx, card_rect.bottom - 6)),
                )

    def _draw_player_dice(self) -> None:
        """Draw the side panel on the right and all dice currently in the tray."""
        side_rect = pygame.Rect(
            self.screen.get_width() - self.SCREEN_MARGIN - self.SIDE_PANEL_WIDTH,
            self.MAP_TOP,
            self.SIDE_PANEL_WIDTH,
            self.screen.get_height() - 2 * self.SCREEN_MARGIN,
        )
        pygame.draw.rect(self.screen, self.theme.FER_NOIR, side_rect)

        title = self.theme.get_font(self.theme.GRID * 2).render(
            "DICE", True, self.theme.OS_CLAIR
        )
        self.screen.blit(title, title.get_rect(midtop=(side_rect.centerx, side_rect.top + 12)))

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

    def _find_die_at(self, pos: tuple[int, int]) -> int | None:
        """Return the index of the die under pos (either in the side tray or in a stat slot)."""
        if self._dice_assignment is None:
            return None
        for index, rect in enumerate(self._get_tray_die_rects()):
            if self._dice_assignment.slot_of(index) is None and rect.collidepoint(pos):
                return index
        _, map_rect = self._get_display_map()
        for slot, rect in self._get_slot_rects(map_rect).items():
            if rect.collidepoint(pos):
                return self._dice_assignment.die_in(slot)
        return None

    def handle_event(self, event: Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            if self._dragged_die is not None:
                old_rect = self._die_rect_at(self._drag_pos)
                self._drag_pos = event.pos
                self.refresh_rects([old_rect.union(self._die_rect_at(self._drag_pos))])
                return
            changed_rects = [
                button.rect
                for button in self.action_buttons.values()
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

            for button in self.action_buttons.values():
                if button.enabled and button.click(event.pos):
                    return
            self._handle_grid_click(event.pos)
            return

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self._dragged_die is not None and self._dice_assignment is not None:
                old_rect = self._die_rect_at(self._drag_pos)
                _, map_rect = self._get_display_map()
                dropped_slot = next(
                    (
                        slot
                        for slot, rect in self._get_slot_rects(map_rect).items()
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
                    *self._get_slot_rects(map_rect).values(),
                    *self._get_tray_die_rects(),
                    self.action_buttons[StateAssignDice].rect,
                ])

    def _handle_grid_click(self, pos: tuple[int, int]) -> bool:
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
                self._get_monster_panel_rect(map_rect),
                self.action_buttons[StatePlayer].rect,
                self.action_buttons[StateMonster].rect,
            ])
            return True
        return False

    handle_grid_click = _handle_grid_click