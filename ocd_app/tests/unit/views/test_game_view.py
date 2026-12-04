import os
from pathlib import Path
from unittest.mock import MagicMock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from fakes.FakeGameManagerService import FakeGameManagerService
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.views.GameView import GameView
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice

ASSETS_DIRECTORY = Path(__file__).resolve().parents[3] / "assets"


def build_sample_map() -> Map:
    tiles = [
        [Tile(True, False, True), Tile(True, False, False), Tile(True, False, False)],
        [Tile(True, False, False), Tile(False, False, False), Tile(True, False, False)],
        [Tile(True, False, False), Tile(True, False, False), Tile(True, True, False)],
    ]
    monster = Monster(5, 2, 2, 1, 1, 2, 2, "orc")
    player = PlayerFactory.create_default("PlayerBase")
    player.move_total = 4
    grid = Grid(tiles=tiles, monster=monster)
    return Map(grid=grid, players=[player])


@pytest.fixture(autouse=True)
def setup_pygame_and_assets(i18n_service: object):
    pygame.init()
    AssetManager.instance(str(ASSETS_DIRECTORY))
    yield
    pygame.quit()


def create_game_view(state_type=StatePlayer):
    screen = pygame.display.set_mode((640, 480))
    sample_map = build_sample_map()
    gm = FakeGameManagerService(sample_map, state_type)
    nav = NavigationManager(lambda s, n: None, screen, Theme())
    view = GameView(screen, nav, gm)
    return view, sample_map, gm


def test_get_tile_at() -> None:
    view, _, _ = create_game_view()
    _, map_rect = view._get_display_map()

    # Click outside the map
    assert view.get_tile_at((0, 0)) is None
    assert view.get_tile_at((map_rect.right + 50, map_rect.bottom + 50)) is None

    # Click inside tile (0, 0)
    assert view.get_tile_at((map_rect.left + 5, map_rect.top + 5)) == (0, 0)

    # Click inside tile (1, 0)
    cols, _ = view.view_model.grid_size
    col_w = map_rect.width / cols
    target_x = int(map_rect.left + 1.5 * col_w)
    target_y = int(map_rect.top + 5)
    assert view.get_tile_at((target_x, target_y)) == (1, 0)


def test_monster_panel_shows_level_and_turn_indicators() -> None:
    view, _, gm = create_game_view()
    gm.turn_number = 4
    view.i18n.getValue = MagicMock(
        side_effect=lambda key: {
            "game_level_indicator": "LEVEL {number}",
            "game_turn_indicator": "TURN {number}",
        }[key]
    )

    with pytest.MonkeyPatch.context() as monkeypatch:
        rendered_labels: list[str] = []
        from ocd_app.views import GameView as game_view_module

        original_fit_text_font = game_view_module.fit_text_font

        def capture_label(text, *args, **kwargs):
            rendered_labels.append(text)
            return original_fit_text_font(text, *args, **kwargs)

        monkeypatch.setattr(game_view_module, "fit_text_font", capture_label)
        view._draw_monster_panel()

    assert rendered_labels == ["LEVEL 1", "TURN 4"]


def test_handle_event_moves_player_during_state_player() -> None:
    view, sample_map, _ = create_game_view(StatePlayer)
    _, map_rect = view._get_display_map()

    cols, _ = view.view_model.grid_size
    col_w = map_rect.width / cols
    target_x = int(map_rect.left + 1.5 * col_w)
    target_y = int(map_rect.top + 5)

    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(target_x, target_y))
    view.handle_event(event)

    assert sample_map.players[0].posx == 1
    assert sample_map.players[0].posy == 0
    assert sample_map.players[0].move_total == 2


def test_handle_event_ignores_grid_click_when_not_in_state_player() -> None:
    view, sample_map, _ = create_game_view(StateRollDice)
    _, map_rect = view._get_display_map()

    cols, _ = view.view_model.grid_size
    col_w = map_rect.width / cols
    target_x = int(map_rect.left + 1.5 * col_w)
    target_y = int(map_rect.top + 5)

    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(target_x, target_y))
    view.handle_event(event)

    assert sample_map.players[0].posx == 0
    assert sample_map.players[0].posy == 0


def test_handle_event_ignores_non_left_click() -> None:
    view, sample_map, _ = create_game_view(StatePlayer)
    _, map_rect = view._get_display_map()

    cols, _ = view.view_model.grid_size
    col_w = map_rect.width / cols
    target_x = int(map_rect.left + 1.5 * col_w)
    target_y = int(map_rect.top + 5)

    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(target_x, target_y))
    view.handle_event(event)

    assert sample_map.players[0].posx == 0
    assert sample_map.players[0].posy == 0


def test_clicking_dice_assigns_then_returns_them_to_the_tray() -> None:
    view, _, _ = create_game_view(StateAssignDice)
    view.dice_tray.set_assignment(DiceAssignmentViewModel((4, 2, 6)))
    die_pos = view.dice_tray.homes[0]

    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=die_pos))
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=die_pos))
    assignment = view.dice_tray.assignment
    assert assignment is not None
    assert assignment.die_in(DiceSlot.MOVE) == 0

    slot_pos = view._get_slot_rects()[DiceSlot.MOVE].center
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=slot_pos))
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=slot_pos))
    assert assignment.slot_of(0) is None


def test_handle_event_button_click_takes_precedence() -> None:
    view, _, _ = create_game_view(StatePlayer)
    button = view.action_buttons[StatePlayer]
    view.view_model.end_turn = MagicMock(return_value=True)

    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=button.rect.center)
    view.handle_event(event)

    view.view_model.end_turn.assert_called_once()


def test_rollback_button_is_enabled_when_an_action_can_be_reversed() -> None:
    view, _, gm = create_game_view(StatePlayer)
    assert not view.rollback_button.enabled

    gm.can_reverse_result = True
    view._sync_action_buttons()
    assert view.rollback_button.enabled

    rollback = MagicMock(return_value=True)
    view.view_model.rollback_last_action = rollback
    view.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN,
            button=1,
            pos=view.rollback_button.rect.center,
        )
    )

    rollback.assert_called_once_with()


def test_handle_event_attacks_monster_when_clicking_the_player_then_the_monster() -> None:
    view, sample_map, _ = create_game_view(StatePlayer)
    _, map_rect = view._get_display_map()

    # Move player right next to the monster (monster is at (2, 2))
    sample_map.players[0].posx = 1
    sample_map.players[0].posy = 2
    sample_map.players[0].attack_total = 4
    sample_map.monsters[0].hp = 5
    sample_map.monsters[0].defense = 1

    cols, rows = view.view_model.grid_size
    col_w = map_rect.width / cols
    row_h = map_rect.height / rows
    player_pos = (int(map_rect.left + 1.5 * col_w), int(map_rect.top + 2.5 * row_h))
    target_pos = (int(map_rect.left + 2.5 * col_w), int(map_rect.top + 2.5 * row_h))

    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=player_pos))
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=target_pos))

    assert sample_map.monsters[0].hp == 4
    assert sample_map.players[0].attack_total == 3


def test_roll_dice_button_enabled_in_state_monster() -> None:
    from ocd_lib.state.StateMonster import StateMonster

    view, _, _ = create_game_view(StateMonster)
    assert view.action_buttons[StateRollDice].enabled
    assert view.action_buttons[StateMonster].enabled

    view.view_model.roll_dice = MagicMock(return_value=True)
    button = view.action_buttons[StateRollDice]
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=button.rect.center))
    view.view_model.roll_dice.assert_called_once()


def test_bot_step_waits_for_dice_tray_animation() -> None:
    view, _, gm = create_game_view(StateRollDice)
    driver = MagicMock()
    driver.speed.delay_ms = 250
    driver.update.return_value = None
    gm.bot_driver = driver

    view._on_bot_step_ready()

    driver.update.assert_called_once_with(250, ready=True)

    view.dice_tray.start_roll((4, 2, 6), DiceAssignmentViewModel((4, 2, 6)))
    driver.update.reset_mock()
    view._on_bot_step_ready()

    driver.update.assert_called_once_with(250, ready=False)


def test_bot_assignment_is_applied_to_the_dice_tray() -> None:
    view, _, _ = create_game_view(StateAssignDice)
    assignment = DiceAssignmentViewModel((4, 2, 6))
    assignment.assign(0, DiceSlot.MOVE)
    assignment.assign(1, DiceSlot.ATTACK)
    assignment.assign(2, DiceSlot.DEFENSE)
    view.view_model.dice_assignment_of = MagicMock(return_value=assignment)
    view.view_model.assign_dice = MagicMock(return_value=False)
    action = AssignDiceAction(0, 0, 1, 2)

    view._play_bot_step(BotStep(BotStepKind.ASSIGN, action))

    assert view.dice_tray.assignment is assignment
    view.view_model.assign_dice.assert_called_once_with(assignment)
