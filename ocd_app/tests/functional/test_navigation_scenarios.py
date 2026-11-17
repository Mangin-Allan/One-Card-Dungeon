"""Functional scenarios: a player goes through the screens of the app, as in the real game."""

import json
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from AppDriver import AppDriver, quit_requested
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.Config import Config
from ocd_app.views.GameView import GameView
from ocd_app.views.HomeView import HomeView
from ocd_app.views.LeaderboardView import LeaderboardView
from ocd_app.views.NewGameView import NewGameView
from ocd_app.views.PauseMenuView import PauseMenuView
from ocd_app.views.SettingsView import SettingsView
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateRollDice import StateRollDice

ASSETS = Path(__file__).resolve().parents[2] / "assets"


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[AppDriver]:
    """The app on the home screen, its files (preferences, saves) in a temporary folder."""
    monkeypatch.setattr(Config, "PREFERENCES_FILE", str(tmp_path / "preferences.json"))
    monkeypatch.setattr(Config, "SAVED_GAME_FOLDER", str(tmp_path / "games"))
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


def test_the_leaderboard_opens_from_home_and_escape_comes_back(app: AppDriver) -> None:
    app.click_at(home_button(app, 2))
    assert isinstance(app.view, LeaderboardView)

    app.press(pygame.K_ESCAPE)

    assert isinstance(app.view, HomeView)


def test_a_volume_changed_in_the_settings_is_kept_in_the_preferences(app: AppDriver) -> None:
    app.click_at(home_button(app, 3))
    assert isinstance(app.view, SettingsView)
    view = app.view

    app.click_at(view.music_minus_button.rect.center)
    app.click_at(view.music_minus_button.rect.center)
    app.click("<")

    assert isinstance(app.view, HomeView)
    saved = json.loads(Path(Config.PREFERENCES_FILE).read_text(encoding="utf-8"))
    assert saved["music_volume"] == 80


def test_quit_asks_the_app_to_close(app: AppDriver) -> None:
    pygame.event.clear()

    app.click_at(home_button(app, 4))

    assert quit_requested()


def test_a_new_game_starts_on_the_dice_roll(app: AppDriver) -> None:
    app.click_at(home_button(app, 0))
    assert isinstance(app.view, NewGameView)

    app.click_at(app.view.start_button.rect.center)

    assert isinstance(app.view, GameView)
    assert app.view.view_model.is_state_active(StateRollDice)


def test_rolling_the_dice_leads_to_their_assignment(app: AppDriver) -> None:
    app.click_at(home_button(app, 0))
    app.click_at(app.view.start_button.rect.center)  # type: ignore[attr-defined]

    app.click("Roll Dice")
    app.wait(3000)  # the dice animation

    view = app.view
    assert isinstance(view, GameView)
    assert view.view_model.is_state_active(StateAssignDice)
    assert all(1 <= value <= 6 for value in view.view_model.player_dice)


def test_the_pause_menu_saves_the_game_before_the_dice_are_rolled(app: AppDriver) -> None:
    app.click_at(home_button(app, 0))
    app.click_at(app.view.start_button.rect.center)  # type: ignore[attr-defined]
    game = app.view
    assert isinstance(game, GameView)

    app.click_at(game.settings_button.rect.center)
    assert isinstance(app.view, PauseMenuView)

    saves = sorted(Path(Config.SAVED_GAME_FOLDER).glob("*.json"))
    labels = [button.label for button in app.buttons()]
    save_label = next(label for label in labels if "save" in label.lower())
    app.click(save_label)

    assert len(sorted(Path(Config.SAVED_GAME_FOLDER).glob("*.json"))) == len(saves) + 1
