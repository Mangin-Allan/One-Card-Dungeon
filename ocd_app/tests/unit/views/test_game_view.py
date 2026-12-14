"""The game screen: the map, the dice, the action buttons, the bots and the end of the game."""

import os
from typing import Any, TypeVar
from unittest.mock import MagicMock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from fakes.FakeGameManagerService import FakeGameManagerService
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from pygame.event import Event
from pygame.rect import Rect

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.RedrawCheck import (
    UpdateSpy,
    click,
    is_full_screen,
    key,
    motion,
    play,
)
from ocd_app.services.Themes import Theme
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.ui.controls.PopupHost import PopupHost
from ocd_app.ui.game.BotEvents import BOT_STEP_READY
from ocd_app.ui.tutorial.TutorialSpotlight import TutorialSpotlight
from ocd_app.view_models.BotSpeed import BotSpeed
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.views.game.EndGamePopupView import EndGamePopupView
from ocd_app.views.game.EndLevelPopupView import EndLevelPopupView
from ocd_app.views.game.PauseMenuPopupView import PauseMenuPopupView
from ocd_app.views.GameView import GameView
from ocd_app.views.HomeView import HomeView
from ocd_app.views.PopupView import PopupView

FRAME_MS = 16  # one frame at 60 fps, as the game loop
P = TypeVar("P", bound=PopupView[Any])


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
def setup_pygame(i18n_service: object):
    pygame.init()
    yield
    pygame.quit()


def build_game(state_type: type[AbcState] = StatePlayer) -> FakeGameManagerService:
    return FakeGameManagerService(build_sample_map(), state_type)


def show(game: FakeGameManagerService, size: tuple[int, int] = (640, 480)) -> GameView:
    """Open the screen of the game as the app does, through the navigation."""
    screen = pygame.display.set_mode(size)
    view = NavigationManager(lambda s, n: GameView(s, n, game), screen, Theme()).current_view
    assert isinstance(view, GameView)
    return view


def create_game_view(state_type: type[AbcState] = StatePlayer) -> tuple[GameView, Map, FakeGameManagerService]:
    game = build_game(state_type)
    return show(game), game.map, game


def press(view: GameView, position: tuple[int, int], button: int = 1) -> None:
    view.handle_event(Event(pygame.MOUSEBUTTONDOWN, button=button, pos=position))


def release(view: GameView, position: tuple[int, int]) -> None:
    view.handle_event(Event(pygame.MOUSEBUTTONUP, button=1, pos=position))


def tap(view: GameView, position: tuple[int, int]) -> None:
    """A click on a die: pressed and released at the same place, without moving."""
    press(view, position)
    release(view, position)


def drag(view: GameView, start: tuple[int, int], end: tuple[int, int]) -> None:
    press(view, start)
    view.handle_event(motion(end))
    release(view, end)


def wait(view: GameView, duration_ms: int) -> None:
    """Let the time pass, frame by frame, as the game loop does."""
    for _ in range(duration_ms // FRAME_MS + 1):
        view.update(FRAME_MS)


def shown_popups(view: GameView, kind: type[P]) -> list[P]:
    """The popups of a kind shown over the game."""
    return [node.view for node in view.root.walk() if isinstance(node, PopupHost) and isinstance(node.view, kind)]


def place_dice(view: GameView) -> None:
    """The dice (4, 2, 6) are rolled and wait in the tray to be assigned."""
    view.view_model.screen.dice.set_assignment(DiceAssignmentViewModel((4, 2, 6)))


# --- The map ------------------------------------------------------------------------------


def test_tile_at() -> None:
    view, _, _ = create_game_view()
    game_map = view.map

    assert game_map.tile_at((0, 0)) is None  # the margin of the screen
    assert game_map.tile_at((game_map.rect.right + 50, game_map.rect.bottom + 50)) is None
    assert game_map.tile_at((game_map.rect.left + 5, game_map.rect.top + 5)) == (0, 0)
    assert game_map.tile_at(game_map.tile_rect(1, 0).center) == (1, 0)
    assert game_map.tile_at(game_map.tile_rect(2, 2).center) == (2, 2)


def test_a_click_on_a_tile_moves_the_player_during_their_turn() -> None:
    view, sample_map, _ = create_game_view(StatePlayer)

    press(view, view.map.tile_rect(1, 0).center)

    player = sample_map.players[0]
    assert (player.posx, player.posy) == (1, 0)
    assert player.move_total == 2


def test_a_click_on_the_map_does_nothing_outside_the_turn_of_the_player() -> None:
    view, sample_map, _ = create_game_view(StateRollDice)

    press(view, view.map.tile_rect(1, 0).center)

    assert (sample_map.players[0].posx, sample_map.players[0].posy) == (0, 0)


def test_a_right_click_on_the_map_does_nothing() -> None:
    view, sample_map, _ = create_game_view(StatePlayer)

    press(view, view.map.tile_rect(1, 0).center, button=3)

    assert (sample_map.players[0].posx, sample_map.players[0].posy) == (0, 0)


def test_a_click_on_the_player_then_on_the_monster_attacks_it() -> None:
    view, sample_map, _ = create_game_view(StatePlayer)
    player, monster = sample_map.players[0], sample_map.monsters[0]
    # The player right next to the monster (at (2, 2)).
    player.posx, player.posy = 1, 2
    player.attack_total = 4
    monster.hp = 5
    monster.defense = 1

    press(view, view.map.tile_rect(1, 2).center)
    press(view, view.map.tile_rect(2, 2).center)

    assert monster.hp == 4
    assert player.attack_total == 3


def test_a_move_redraws_only_what_changes() -> None:
    view, _, _ = create_game_view(StatePlayer)
    target = view.map.tile_rect(1, 0).center

    with UpdateSpy(view.screen) as spy:
        updates = play(view, spy, [motion(target), click(target)])

    assert updates[-1]  # the tiles of the player, and the veils of the zones
    assert not any(is_full_screen(rects, view.screen) for rects in updates)


# --- The dice -----------------------------------------------------------------------------


def test_a_click_puts_a_die_in_the_first_free_slot_and_another_one_puts_it_back() -> None:
    view, _, _ = create_game_view(StateAssignDice)
    place_dice(view)
    dice = view.view_model.screen.dice
    die = view.dice.dice[0]
    move_slot = view.player_panel.slot_rect(DiceSlot.MOVE)

    tap(view, die.rect.center)

    assert dice.slots.value == (DiceSlot.MOVE, None, None)
    assert die.rect == move_slot

    tap(view, move_slot.center)

    assert dice.slots.value == (None, None, None)
    assert die.rect == view.dice_tray.home(0)


def test_a_die_dropped_on_a_slot_goes_there_and_elsewhere_goes_back_to_the_tray() -> None:
    view, _, _ = create_game_view(StateAssignDice)
    place_dice(view)
    dice = view.view_model.screen.dice
    die = view.dice.dice[1]
    attack_slot = view.player_panel.slot_rect(DiceSlot.ATTACK)

    drag(view, die.rect.center, attack_slot.center)

    assert dice.slots.value == (None, DiceSlot.ATTACK, None)
    assert die.rect == attack_slot

    drag(view, attack_slot.center, view.map.rect.center)

    assert dice.slots.value == (None, None, None)
    assert die.rect == view.dice_tray.home(1)


def test_a_dragged_die_redraws_only_what_it_crosses() -> None:
    view, _, _ = create_game_view(StateAssignDice)
    place_dice(view)
    start = view.dice.dice[0].rect.center
    slot = view.player_panel.slot_rect(DiceSlot.DEFENSE).center
    events = [
        motion(start),
        Event(pygame.MOUSEBUTTONDOWN, button=1, pos=start),
        motion(slot),
        Event(pygame.MOUSEBUTTONUP, button=1, pos=slot),
    ]

    with UpdateSpy(view.screen) as spy:
        updates = play(view, spy, events)

    assert view.view_model.screen.dice.slots.value == (DiceSlot.DEFENSE, None, None)
    assert not any(is_full_screen(rects, view.screen) for rects in updates)


def test_the_assign_button_appears_once_every_die_is_placed() -> None:
    view, _, game = create_game_view(StateAssignDice)
    game.on_next = lambda: game.set_state(StatePlayer)
    place_dice(view)
    assign = view.action_buttons[StateAssignDice]

    for die in view.dice.dice[:2]:
        tap(view, die.rect.center)
    assert not assign.visible
    tap(view, view.dice.dice[2].rect.center)
    assert assign.visible

    press(view, assign.rect.center)

    assert isinstance(game.state(), StatePlayer)
    assert view.view_model.screen.dice.assignment is None
    assert not view.dice.visible
    assert view.action_buttons[StatePlayer].visible


def test_after_the_monsters_the_roll_button_rolls_the_dice_of_the_next_turn() -> None:
    game = build_game(StateMonster)
    following: dict[type[AbcState], type[AbcState]] = {StateMonster: StateRollDice, StateRollDice: StateAssignDice}
    game.on_next = lambda: game.set_state(following[type(game.state())])
    view = show(game)
    roll = view.action_buttons[StateMonster]
    assert roll is view.action_buttons[StateRollDice]
    assert roll.visible

    press(view, roll.rect.center)

    assert [type(action) for action in game.executed] == [RollDiceAction]
    assert isinstance(game.state(), StateAssignDice)
    assert view.view_model.screen.dice.rolling.value
    assert not roll.visible


def test_the_dice_can_be_placed_once_they_have_stopped_rolling() -> None:
    game = build_game(StateRollDice)
    game.on_next = lambda: game.set_state(StateAssignDice)
    view = show(game)
    dice = view.view_model.screen.dice
    press(view, view.action_buttons[StateRollDice].rect.center)
    die = view.dice.dice[0]

    tap(view, die.rect.center)
    assert dice.slots.value == (None, None, None)  # it rolls

    wait(view, DiceRollAnimation.DURATION_MS)

    assert not dice.rolling.value
    assert dice.faces.value == view.view_model.info.player_dice
    tap(view, die.rect.center)
    assert dice.slots.value == (DiceSlot.MOVE, None, None)


def test_the_screen_keeps_the_dice_when_the_window_is_resized() -> None:
    view, _, _ = create_game_view(StateAssignDice)
    place_dice(view)
    tap(view, view.dice.dice[0].rect.center)

    view.resize(pygame.display.set_mode((1024, 768)))

    assert view.player_panel.rect.right == 1024 - GameView.SCREEN_MARGIN
    assert view.view_model.screen.dice.slots.value == (DiceSlot.MOVE, None, None)
    assert view.dice.dice[0].rect == view.player_panel.slot_rect(DiceSlot.MOVE)


def test_the_dice_of_a_character_with_a_skill_are_in_the_tray_even_if_it_was_hidden() -> None:
    game = build_game(StateMonster)
    game.map.players[0] = PlayerFactory.create_default("Witch")
    following: dict[type[AbcState], type[AbcState]] = {StateMonster: StateRollDice, StateRollDice: StateAssignDice}
    game.on_next = lambda: game.set_state(following[type(game.state())])
    view = show(game)  # the tray is hidden until the dice are rolled
    view.resize(pygame.display.set_mode((1024, 768)))

    press(view, view.action_buttons[StateMonster].rect.center)

    assert view.dice_tray.visible
    assert [die.rect for die in view.dice.dice] == [view.dice_tray.home(i) for i in range(3)]
    assert view.skill_button is not None
    assert view.dice_tray.rect.right < view.skill_button.rect.left


# --- The panels ---------------------------------------------------------------------------


def regions_over(rects: list[Rect], area: Rect) -> list[Rect]:
    """The regions pushed to the display that touch an area of the screen."""
    return [rect for rect in rects if rect.colliderect(area)]


def test_the_dice_given_to_the_stats_redraw_the_bottom_of_their_cards_not_the_player_panel() -> None:
    game = build_game(StateAssignDice)
    game.map.players[0].dices = (4, 2, 6)
    game.on_next = lambda: game.set_state(StatePlayer)
    view = show(game)
    for die in view.dice.dice:
        tap(view, die.rect.center)
    panel = view.player_panel

    with UpdateSpy(view.screen) as spy:
        (updates,) = play(view, spy, [click(view.action_buttons[StateAssignDice].rect.center)])

    regions = regions_over(updates, panel.rect)
    assert [label.text for label in panel.total_labels[:3]] == ["5", "3", "7"]
    assert regions  # the totals of the turn, in place of the slots and of the dice
    assert all(any(card.rect.contains(rect) for card in panel.cards) for rect in regions)
    assert not any(rect.colliderect(panel.name.rect) or rect.colliderect(panel.base_labels[0].rect) for rect in regions)


def test_a_new_turn_redraws_its_line_not_the_monster_panel(monkeypatch: pytest.MonkeyPatch) -> None:
    i18n = InternationalisationService.getInstance()
    monkeypatch.setattr(i18n, "getValue", lambda key: "TURN {number}" if key == "game_turn_indicator" else key)
    view, _, game = create_game_view(StatePlayer)
    panel = view.monster_panel

    game.board().turn_number = 2
    with UpdateSpy(view.screen) as spy:
        view.view_model.screen.refresh()
        view.update(FRAME_MS)

    assert panel.turn_label.text == "TURN 2"
    assert regions_over(spy.rects, panel.rect) == [panel.turn_label.rect]


def test_a_stat_of_the_partner_redraws_only_its_value() -> None:
    game_map = build_sample_map()
    game_map.players.append(PlayerFactory.create_default("PlayerBase"))
    game = FakeGameManagerService(game_map, StateRollDice)
    view = show(game)
    panel = view.partner_panel
    assert panel is not None

    game_map.players[1].attack_total = 9
    with UpdateSpy(view.screen) as spy:
        view.view_model.screen.refresh()
        view.update(FRAME_MS)

    assert panel.stat_labels[1].text == "9"
    assert regions_over(spy.rects, panel.rect) == [panel.stat_labels[1].rect]


# --- The buttons --------------------------------------------------------------------------


def test_the_end_turn_button_lets_the_monsters_play() -> None:
    view, _, game = create_game_view(StatePlayer)
    game.on_next = lambda: game.set_state(StateMonster)
    end_turn = view.action_buttons[StatePlayer]
    assert end_turn.visible

    press(view, end_turn.rect.center)

    assert game.next_calls == 1
    assert not end_turn.visible
    assert view.action_buttons[StateMonster].visible


def test_the_undo_button_is_shown_when_the_last_action_can_be_reversed() -> None:
    view, _, game = create_game_view(StatePlayer)
    assert not view.rollback_button.visible

    game.can_reverse_result = True
    view.view_model.screen.refresh()
    assert view.rollback_button.visible

    press(view, view.rollback_button.rect.center)

    assert game.reverse_calls == 1


def test_the_gear_opens_the_pause_menu_between_two_turns_only() -> None:
    view, _, game = create_game_view(StatePlayer)
    assert not view.settings_button.enabled

    game.set_state(StateRollDice)
    view.view_model.screen.refresh()
    assert view.settings_button.enabled
    press(view, view.settings_button.rect.center)

    (menu,) = shown_popups(view, PauseMenuPopupView)
    assert menu.view_model is view.view_model.popups.pause_menu.value
    assert view.navigation_manager.current_view is view  # the game stays behind the menu


def test_rules_tutorial_uses_composable_game_targets() -> None:
    view, _, game = create_game_view(StatePlayer)
    game.set_state(StateRollDice)
    view.view_model.screen.refresh()
    press(view, view.settings_button.rect.center)
    (menu,) = shown_popups(view, PauseMenuPopupView)

    press(view, menu.buttons[1].rect.center)

    assert menu.view_model.tutorial_step.value == 0
    (spotlight,) = [
        node for node in view.root.walk() if isinstance(node, TutorialSpotlight)
    ]
    assert spotlight._step == 0
    assert spotlight._targets_by_name["map"] == (view.map,)


def test_the_game_under_the_pause_menu_waits_until_it_is_resumed() -> None:
    view, _, game = create_game_view(StateRollDice)
    press(view, view.settings_button.rect.center)
    roll = view.action_buttons[StateRollDice]

    press(view, roll.rect.center)  # under the menu: nothing happens
    assert game.executed == []

    view.handle_event(key(pygame.K_ESCAPE))  # Escape resumes the game
    assert not shown_popups(view, PauseMenuPopupView)
    press(view, roll.rect.center)
    assert [type(action) for action in game.executed] == [RollDiceAction]


def test_the_end_of_the_game_opens_over_the_last_move() -> None:
    view, _, game = create_game_view(StatePlayer)
    game.on_next = lambda: game.set_state(StateGameOver)

    press(view, view.action_buttons[StatePlayer].rect.center)

    (end,) = shown_popups(view, EndGamePopupView)
    assert not end.view_model.won
    # The game stays behind the popup, and nothing can be played there anymore.
    assert view.navigation_manager.current_view is view
    assert not any(button.visible for button in view.action_buttons.values())


def go_to_the_next_level(game: FakeGameManagerService) -> None:
    """The reward is chosen: the game goes to the second level."""
    board = game.board()
    board.current_map = build_sample_map()
    board.current_map_index = 1
    game.set_state(StateRollDice)


def test_the_reward_of_a_cleared_level_closes_its_popup_and_shows_the_next_level() -> None:
    view, _, game = create_game_view(StatePlayer)
    steps = iter([lambda: game.set_state(StateEndLvl), lambda: go_to_the_next_level(game)])
    game.on_next = lambda: next(steps)()

    press(view, view.action_buttons[StatePlayer].rect.center)
    (rewards,) = shown_popups(view, EndLevelPopupView)
    press(view, rewards.buttons[1].rect.center)  # +1 move

    assert not shown_popups(view, EndLevelPopupView)
    assert [type(action) for action in game.executed] == [RewardStatAction]
    assert view.view_model.screen.board_info.value.level == 1
    assert view.view_model.context.current_map is game.board().current_map
    assert view.action_buttons[StateRollDice].visible


# --- Multiplayer --------------------------------------------------------------------------


def test_the_turn_of_the_monsters_is_waited_for_once_the_turn_is_ended_in_multiplayer() -> None:
    game = build_game(StatePlayer)
    game.multiplayer = True
    view = show(game)
    end_turn = view.action_buttons[StatePlayer]

    press(view, end_turn.rect.center)

    assert not end_turn.visible
    assert view.waiting_button.visible
    assert view.waiting_button.label == "game_monster_turn"

    game.set_state(StateRollDice)  # the game server made the monsters play
    view.view_model.commands.on_network_update()

    assert not view.waiting_button.visible
    assert view.action_buttons[StateRollDice].visible


def test_a_state_of_the_game_server_is_shown_at_the_next_frame() -> None:
    game = build_game(StateRollDice)
    game.multiplayer = True
    game.synced = False
    view = show(game)
    syncing = view.view_model.screen.syncing
    assert syncing.value
    assert game.on_state_updated is not None

    game.on_state_updated()  # on the thread of the connection

    assert syncing.value
    MainThreadExecutor.run_pending()
    assert not syncing.value


# --- A game played by the bot -------------------------------------------------------------


class FakeBotDriver:
    """The bot that plays the game, without its mind: the test sees what the screen asks it."""

    def __init__(self) -> None:
        self.paused = False
        self.speed = BotSpeed.NORMAL
        self.update = MagicMock(return_value=None)
        self.abandon_turn = MagicMock()
        self.cancel = MagicMock()

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def toggle_speed(self) -> None:
        self.speed = BotSpeed.FAST if self.speed is BotSpeed.NORMAL else BotSpeed.NORMAL


def bot_game(state_type: type[AbcState] = StateRollDice) -> tuple[FakeGameManagerService, FakeBotDriver]:
    game = build_game(state_type)
    driver = FakeBotDriver()
    game.bot_driver = driver  # type: ignore[assignment]
    return game, driver


def test_the_bot_plays_at_the_ticks_of_its_timer_once_the_dice_have_stopped_rolling() -> None:
    game, driver = bot_game(StateRollDice)
    view = show(game)

    view.handle_event(Event(BOT_STEP_READY))

    driver.update.assert_called_once_with(BotSpeed.NORMAL.delay_ms, ready=True)

    view.view_model.screen.dice.start_roll((4, 2, 6), DiceAssignmentViewModel((4, 2, 6)))
    driver.update.reset_mock()
    view.handle_event(Event(BOT_STEP_READY))

    driver.update.assert_called_once_with(BotSpeed.NORMAL.delay_ms, ready=False)


def test_the_dice_placed_by_the_bot_are_shown_in_their_slots_and_given_to_its_stats() -> None:
    game, _ = bot_game(StateAssignDice)
    view = show(game)
    vm = view.view_model
    assignment = DiceAssignmentViewModel((4, 2, 6))
    assignment.assign(0, DiceSlot.MOVE)
    assignment.assign(1, DiceSlot.ATTACK)
    assignment.assign(2, DiceSlot.DEFENSE)
    vm.bot.dice_assignment_of = MagicMock(return_value=assignment)
    vm.turn.assign_dice = MagicMock(return_value=False)

    vm.bot.play_bot_step(BotStep(BotStepKind.ASSIGN, AssignDiceAction(0, 0, 1, 2)))

    assert vm.screen.dice.assignment is assignment
    vm.turn.assign_dice.assert_called_once_with(assignment)
    assert view.dice.dice[1].rect == view.player_panel.slot_rect(DiceSlot.ATTACK)


def test_the_dice_of_the_bot_can_not_be_placed_by_hand() -> None:
    game, _ = bot_game(StateAssignDice)
    view = show(game)

    tap(view, view.dice.dice[0].rect.center)

    assert view.view_model.screen.dice.slots.value == (None, None, None)


def test_the_buttons_of_a_game_played_by_the_bot_pause_it_speed_it_up_and_leave_it() -> None:
    game, driver = bot_game(StateRollDice)
    view = show(game)
    pause, speed, leave = view.spectator_buttons
    assert not any(button.visible for button in view.action_buttons.values())
    assert not view.waiting_button.visible
    assert (pause.label, speed.label, leave.label) == ("game_bot_pause", "x1", "game_bot_exit")

    press(view, pause.rect.center)
    press(view, speed.rect.center)

    assert driver.paused
    assert driver.speed is BotSpeed.FAST
    assert (pause.label, speed.label) == ("game_bot_play", "x2")

    press(view, leave.rect.center)

    driver.cancel.assert_called_once_with()
    assert game.left
    assert isinstance(view.navigation_manager.current_view, HomeView)


def test_the_clock_of_the_bot_follows_its_speed_and_stops_when_the_player_leaves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    timers: list[tuple[int, int]] = []
    monkeypatch.setattr(pygame.time, "set_timer", lambda event, delay: timers.append((event, delay)))
    game, _ = bot_game(StateRollDice)
    view = show(game)
    _, speed, leave = view.spectator_buttons

    press(view, speed.rect.center)
    press(view, leave.rect.center)

    assert timers == [
        (BOT_STEP_READY, BotSpeed.NORMAL.delay_ms),
        (BOT_STEP_READY, BotSpeed.FAST.delay_ms),
        (BOT_STEP_READY, 0),
    ]


def test_the_bot_chooses_its_reward_at_the_ticks_of_its_timer() -> None:
    game, driver = bot_game(StateEndLvl)
    game.on_next = lambda: go_to_the_next_level(game)
    view = show(game)
    view.view_model.popups.open_end_level()
    (rewards,) = shown_popups(view, EndLevelPopupView)
    driver.update.return_value = BotStep(BotStepKind.REWARD, RewardStatAction(0, defense=1))

    press(view, rewards.buttons[0].rect.center)  # the buttons are for the bot
    assert game.executed == []
    view.handle_event(Event(BOT_STEP_READY))  # the popup takes the events, not the ticks

    driver.update.assert_called_once_with(BotSpeed.NORMAL.delay_ms)
    assert [type(action) for action in game.executed] == [RewardStatAction]
    assert not shown_popups(view, EndLevelPopupView)
    assert view.view_model.context.level == 1


def test_a_game_without_bot_stops_the_clock_left_by_a_previous_one(monkeypatch: pytest.MonkeyPatch) -> None:
    timers: list[tuple[int, int]] = []
    monkeypatch.setattr(pygame.time, "set_timer", lambda event, delay: timers.append((event, delay)))

    show(build_game())

    assert timers == [(BOT_STEP_READY, 0)]


def test_a_closed_screen_stops_the_clock_of_the_bot(monkeypatch: pytest.MonkeyPatch) -> None:
    timers: list[tuple[int, int]] = []
    monkeypatch.setattr(pygame.time, "set_timer", lambda event, delay: timers.append((event, delay)))
    game, _ = bot_game(StateRollDice)
    view = show(game)

    view.dispose()

    assert timers == [(BOT_STEP_READY, BotSpeed.NORMAL.delay_ms), (BOT_STEP_READY, 0)]


# --- The end of the screen ----------------------------------------------------------------


def test_a_closed_screen_stops_following_the_game() -> None:
    game = build_game()
    entities = [*game.map.monsters, *game.map.players]
    listeners = [len(entity._change_listeners) for entity in entities]
    view = show(game)
    vm = view.view_model
    assert vm.screen.board_info.subscriber_count > 0

    view.dispose()

    assert [len(entity._change_listeners) for entity in entities] == listeners
    screen = vm.screen
    followed = (
        screen.board_info, screen.monster_info, screen.player_info, screen.controls, screen.syncing,
        screen.dice.faces, screen.dice.slots,
    )
    assert all(observable.subscriber_count == 0 for observable in followed)
