import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.AbcGameManagerService import AbcGameManagerService
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from ocd_app.surfaces.MapSurface import MapSurface
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_app.views.AbcView import AbcView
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
    DICE_ROW_HEIGHT = 64
    SCREEN_MARGIN = 16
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
        self._monster_image = self._get_asset(self.view_model.monster_name.lower())
        self._stat_assets = {
            stat.icon_name: self._get_asset(stat.icon_name)
            for stat in self.view_model.monster_stats
        }
        self._dice_asset = self._get_asset("dice_black")
        self._pip_assets = {
            value: self._get_asset(f"pips_{value}") for value in range(1, 7)
        }

        self.changed: list[pygame.Rect] = []
        self.map = MapSurface(
            self.view_model.current_map,
            self.view_model.level,
            self.changed,
        )
        self.action_buttons = self._create_action_buttons()
        self._sync_action_buttons()
        super().__init__(screen, navigation_manager)

    def draw(self) -> None:
        self.screen.fill(self.theme.CHARBON)
        PixelFrame(self.screen.get_rect(), self.theme).draw(self.screen)
        self.map.draw_changed()
        self.changed.clear()
        map_surface, map_rect = self._get_display_map()
        self.screen.blit(map_surface, map_rect)
        self._draw_monster_panel(map_rect)
        self._draw_player_dice(map_rect)
        for button in self.action_buttons.values():
            button.draw(self.screen)

    def _get_display_map(self) -> tuple[Surface, pygame.Rect]:
        """Return a reduced map surface while reserving space for the dice row."""
        available_height = (
            self.screen.get_height()
            - self.MAP_TOP
            - self.theme.GRID
            - self.MONSTER_PANEL_HEIGHT
            - self.theme.GRID
            - self.DICE_ROW_HEIGHT
            - self.SCREEN_MARGIN
        )
        available_width = self.screen.get_width() - 2 * self.SCREEN_MARGIN
        scale = min(
            1.0,
            available_width / self.map.get_width(),
            available_height / self.map.get_height(),
        )
        size = (
            max(1, round(self.map.get_width() * scale)),
            max(1, round(self.map.get_height() * scale)),
        )
        display_map = self.map if size == self.map.get_size() else pygame.transform.scale(self.map, size)
        map_rect = display_map.get_rect(topleft=(self.SCREEN_MARGIN, self.MAP_TOP))
        return display_map, map_rect

    def _create_action_buttons(self) -> dict[type[AbcState], Button]:
        width, height = self.ACTION_BUTTON_SIZE
        state_buttons: dict[type[AbcState], Button] = {}
        button_configs = (
            (StateRollDice, "Roll Dice", True, self._on_roll_dice),
            (StateAssignDice, "Assign Dice", False, self._on_assign_dice),
            (StatePlayer, "End Turn", False, self._on_end_turn),
            (StateMonster, "End Turn", False, self._on_end_turn_monster),
        )
        for index, (state_type, label, primary, callback) in enumerate(button_configs):
            rect = pygame.Rect(
                self.screen.get_width() - self.SCREEN_MARGIN - width,
                self.screen.get_height()
                - self.SCREEN_MARGIN
                - height * (index + 1),
                width,
                height,
            )
            state_buttons[state_type] = Button(
                rect,
                self.theme,
                label,
                callback,
                primary=primary,
            )
        return state_buttons

    def _sync_action_buttons(self) -> None:
        for state_type, button in self.action_buttons.items():
            button.enabled = self.view_model.is_state_active(state_type)

    def _on_roll_dice(self) -> None:
        if self.view_model.roll_dice():
            self._sync_action_buttons()
            self.refresh()

    def _on_assign_dice(self) -> None:
        if self.view_model.assign_dice():
            self._sync_action_buttons()
            self.refresh()

    def _on_end_turn(self) -> None:
        if self.view_model.end_turn():
            self._sync_action_buttons()
            self.refresh()

    def _on_end_turn_monster(self) -> None:
        if self.view_model.end_turn_monster():
            self._sync_action_buttons()
            self.refresh()

    def _get_asset(self, name: str) -> Surface:
        asset = AssetManager.instance().get(name)
        if asset is None:
            raise FileNotFoundError(f"Asset '{name}' was not found.")
        return asset

    def _draw_monster_panel(self, map_rect: pygame.Rect) -> None:
        panel_rect = pygame.Rect(
            16,
            map_rect.bottom + self.theme.GRID,
            self.screen.get_width() - 32,
            112,
        )
        pygame.draw.rect(self.screen, self.theme.FER_NOIR, panel_rect)

        monster_image = pygame.transform.scale(self._monster_image, (64, 64))
        self.screen.blit(monster_image, (panel_rect.left + 8, panel_rect.top + 12))

        stat_font = self.theme.get_font(self.theme.GRID * 3)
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
            icon = pygame.transform.scale(self._stat_assets[stat.icon_name], (32, 32))
            self.screen.blit(icon, icon.get_rect(midtop=(card_rect.centerx, card_rect.top + 6)))
            monster_value = stat_font.render(str(stat.value), True, self.theme.OS_CLAIR)
            self.screen.blit(monster_value, monster_value.get_rect(midtop=(
                card_rect.centerx,
                card_rect.top + 45,
            )))
            player_value = stat_font.render(
                str(self.view_model.player_stats[index]),
                True,
                self.theme.OS_CLAIR,
            )
            self.screen.blit(player_value, player_value.get_rect(midbottom=(
                card_rect.centerx,
                card_rect.bottom - 6,
            )))

    def _draw_player_dice(self, map_rect: pygame.Rect) -> None:
        dice_size = 48
        y = map_rect.bottom + self.theme.GRID + self.MONSTER_PANEL_HEIGHT + self.theme.GRID
        for index, value in enumerate(self.view_model.player_dice):
            die = pygame.transform.scale(self._dice_asset, (dice_size, dice_size)).copy()
            if value:
                pip = pygame.transform.scale(self._pip_assets[value], (dice_size, dice_size))
                die.blit(pip, (0, 0))
            self.screen.blit(die, (self.SCREEN_MARGIN + index * (dice_size + 8), y))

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

    def handle_event(self, event: Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in self.action_buttons.values():
                if button.click(event.pos):
                    return
            self._handle_grid_click(event.pos)

    def _handle_grid_click(self, pos: tuple[int, int]) -> bool:
        if not self.view_model.is_state_active(StatePlayer):
            return False
        tile = self.get_tile_at(pos)
        if tile is None:
            return False
        executed = self.view_model.on_grid_click(tile[0], tile[1])
        if executed:
            self._sync_action_buttons()
            self.refresh()
            return True
        return False

    handle_grid_click = _handle_grid_click
