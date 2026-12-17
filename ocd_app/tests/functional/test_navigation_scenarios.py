"""Functional scenarios: a player goes through the screens of the app, as in the real game."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pygame
import pytest
from AppDriver import AppDriver, quit_requested
from fakes.FakeSaveService import FakeSaveService
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.Config import Config
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.services.Preferences import Language, PreferencesStore
from ocd_app.services.RedrawCheck import UpdateSpy, play
from ocd_app.services.RedrawCheck import click as click_event
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.PopupHost import PopupHost
from ocd_app.views.game.EndGamePopupView import EndGamePopupView
from ocd_app.views.game.PauseMenuPopupView import PauseMenuPopupView
from ocd_app.views.GameView import GameView
from ocd_app.views.HomeView import HomeView
from ocd_app.views.LeaderboardView import LeaderboardView
from ocd_app.views.NewGameView import NewGameView
from ocd_app.views.PopupView import PopupView
from ocd_app.views.SettingsView import SettingsView
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice

ASSETS = Path(__file__).resolve().parents[2] / "assets"


@pytest.fixture
def app(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    i18n_service: object,
) -> Iterator[AppDriver]:
    """The app on the home screen, its preferences in a temporary folder (the saves are in memory)."""
    monkeypatch.setattr(Config, "PREFERENCES_FILE", str(tmp_path / "preferences.json"))
    monkeypatch.setattr(PreferencesStore, "_instance", None)
    PreferencesStore.instance(Path(Config.PREFERENCES_FILE))
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    screen = pygame.display.set_mode(Config.MIN_WINDOW_SIZE)
    AssetManager.instance(str(ASSETS))
    yield AppDriver(screen, HomeView)
    pygame.quit()


def home_button(app: AppDriver, index: int) -> tuple[int, int]:
    """The center of a button of the home menu (they are only placed when drawn)."""
    view = app.view
    assert isinstance(view, HomeView)
    return view.buttons[index].rect.center


def new_game_button(app: AppDriver, label: str) -> tuple[int, int]:
    """The center of the button of the New Game screen with this label."""
    view = app.view
    assert isinstance(view, NewGameView)
    return next(
        node.rect.center for node in view.root.walk() if isinstance(node, ButtonNode) and node.label == label
    )


def shown_popup(view: GameView) -> PopupView[Any]:
    """The popup shown over the game."""
    (popup,) = [node.view for node in view.root.walk() if isinstance(node, PopupHost)]
    return popup


def settings_button(view: SettingsView, label: str, index: int = 0) -> ButtonNode:
    """The index-th button of the settings screen with this label, in the order of the screen."""
    return [node for node in view.root.walk() if isinstance(node, ButtonNode) and node.label == label][index]


def language_button(view: SettingsView, language: Language) -> ButtonNode:
    return settings_button(view, SettingsView.LANGUAGE_NAMES[language])


def test_the_leaderboard_opens_from_home_and_escape_comes_back(app: AppDriver) -> None:
    app.click(home_button(app, 2))
    assert isinstance(app.view, LeaderboardView)

    app.press(pygame.K_ESCAPE)

    assert isinstance(app.view, HomeView)


def test_a_volume_changed_in_the_settings_is_kept_in_the_preferences(app: AppDriver) -> None:
    app.click(home_button(app, 3))
    assert isinstance(app.view, SettingsView)
    view = app.view

    app.click(settings_button(view, "-").rect.center)
    app.click(settings_button(view, "-").rect.center)
    app.click(view.back_button.rect.center)

    assert isinstance(app.view, HomeView)
    saved = json.loads(Path(Config.PREFERENCES_FILE).read_text(encoding="utf-8"))
    assert saved["music_volume"] == 80


def test_changing_language_updates_the_settings_screen_immediately(
    app: AppDriver, i18n_service: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_get_value = i18n_service.getValue

    def get_value(key: str) -> str:
        if key.startswith("settings_"):
            language = PreferencesStore.instance().preferences.language
            prefix = "F " if language is Language.FRENCH else "ENGLISH LANGUAGE "
            return f"{prefix}{key}"
        return original_get_value(key)

    monkeypatch.setattr(i18n_service, "getValue", get_value)
    app.click(home_button(app, 3))
    view = app.view
    assert isinstance(view, SettingsView)
    french_title = view.title.text
    french_label = view.row_labels[0].text
    title_center = view.title.rect.center

    with UpdateSpy(view.screen) as spy:
        play(view, spy, [click_event(language_button(view, Language.ENGLISH).rect.center)])

    assert view.title.text == "ENGLISH LANGUAGE settings_title" != french_title
    assert view.row_labels[0].text == "ENGLISH LANGUAGE settings_language" != french_label
    assert view.title.rect.center == title_center
    assert language_button(view, Language.ENGLISH).selected
    assert not language_button(view, Language.FRENCH).selected
    assert spy.rects
    assert all(rect.size != view.screen.get_size() for rect in spy.rects)


def test_quit_asks_the_app_to_close(app: AppDriver) -> None:
    pygame.event.clear()

    app.click(home_button(app, 4))

    assert quit_requested()


def test_a_new_game_starts_on_the_dice_roll(app: AppDriver) -> None:
    app.click(home_button(app, 0))
    assert isinstance(app.view, NewGameView)

    app.click(new_game_button(app, "new_game_start_button"))

    assert isinstance(app.view, GameView)
    assert app.view.view_model.context.is_state_active(StateRollDice)


def test_a_game_with_a_bot_partner_rolls_the_dice_of_both_players(app: AppDriver) -> None:
    app.click(home_button(app, 0))
    assert isinstance(app.view, NewGameView)
    app.click(new_game_button(app, "new_game_add_bot"))
    app.click(new_game_button(app, "new_game_start_button"))

    game_view = app.view
    assert isinstance(game_view, GameView)
    assert game_view.view_model.context.game_manager.has_partner_bot
    app.click(game_view.action_buttons[StateRollDice].rect.center)
    app.wait(3000)  # the dice animation

    assert game_view.view_model.context.is_state_active(StateAssignDice)
    assert game_view.view_model.context.game_manager.rolled_players == [0, 1]
    game_view.view_model.context.game_manager.leave()


def test_rolling_the_dice_leads_to_their_assignment(app: AppDriver) -> None:
    app.click(home_button(app, 0))
    app.click(new_game_button(app, "new_game_start_button"))

    app.click(app.view.action_buttons[StateRollDice].rect.center)  # type: ignore[attr-defined]
    app.wait(3000)  # the dice animation

    view = app.view
    assert isinstance(view, GameView)
    assert view.view_model.context.is_state_active(StateAssignDice)
    assert all(1 <= value <= 6 for value in view.view_model.info.player_dice)


def test_the_pause_menu_saves_the_game_before_the_dice_are_rolled(
    app: AppDriver, save_service: FakeSaveService
) -> None:
    app.click(home_button(app, 0))
    app.click(new_game_button(app, "new_game_start_button"))
    game = app.view
    assert isinstance(game, GameView)

    app.click(game.settings_button.rect.center)
    menu = shown_popup(game)
    assert isinstance(menu, PauseMenuPopupView)

    save_and_exit = next(
        button
        for button in menu.buttons
        if button.label == menu.i18n.getValue("pause_save_and_exit")
    )
    app.click(save_and_exit.rect.center)

    assert len(save_service.saves) == 1
    assert isinstance(app.view, HomeView)


def test_ending_the_turn_on_the_cleared_last_level_shows_the_victory(app: AppDriver) -> None:
    app.click(home_button(app, 0))
    app.click(new_game_button(app, "new_game_start_button"))
    game = app.view
    assert isinstance(game, GameView)
    # The player has just killed the monsters of the last level.
    game_manager = game.view_model.context.game_manager
    assert isinstance(game_manager, LibGameManagerService)
    board = game_manager.board()
    board.createMap(len(board.grids) - 1)
    assert board.current_map is not None
    for monster in board.current_map.monsters:
        monster.hp = 0
    game_manager.manager.state = StatePlayer(board)
    game.navigation_manager.goto(lambda screen, manager: GameView(screen, manager, game_manager))
    last_level = app.view

    assert isinstance(last_level, GameView)

    app.click(last_level.action_buttons[StatePlayer].rect.center)

    end = shown_popup(last_level)
    assert isinstance(end, EndGamePopupView)
    assert end.view_model.won
