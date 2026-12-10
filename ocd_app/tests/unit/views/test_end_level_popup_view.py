"""The rewards popup of the end of a level, described by nodes."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator
from unittest.mock import MagicMock, Mock

import pygame
import pytest
from fakes.PopupScreen import PopupScreen
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.RedrawCheck import UpdateSpy, click, is_full_screen, motion, play
from ocd_app.services.Themes import Theme
from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel
from ocd_app.views.game.EndLevelPopupView import EndLevelPopupView
from ocd_lib.actions.RewardStatAction import RewardStatAction
from pygame import Surface

SCREEN_SIZE: tuple[int, int] = (640, 480)
STATS = (("move", 1), ("attack", 6), ("defense", 2), ("range", 1))


@pytest.fixture(autouse=True)
def translations(i18n_service: object) -> None:
    """Provide in-memory labels without loading translation assets."""


@pytest.fixture
def screen() -> Iterator[Surface]:
    pygame.init()
    surface = pygame.display.set_mode(SCREEN_SIZE)
    yield surface
    pygame.quit()


def make_popup(
    screen: Surface, *, hp: int = 3, bot_driver: BotDriver | None = None
) -> tuple[PopupScreen, EndLevelPopupView, Mock, Mock, Mock]:
    """The popup on a screen; the mocks are the heal, the stat upgrade and the closing of the popup."""
    navigation = MagicMock(spec=NavigationManager)
    navigation.theme = Theme()
    on_heal, on_upgrade, on_chosen = Mock(), Mock(), Mock()
    view_model = EndLvlViewModel(hp, 6, STATS, on_heal, on_upgrade, bot_driver=bot_driver, on_chosen=on_chosen)
    popup = EndLevelPopupView(navigation.theme, view_model)
    view = PopupScreen(screen, navigation, popup)
    navigation.current_view = view
    return view, popup, on_heal, on_upgrade, on_chosen


def test_the_popup_pushes_only_what_changes(screen: Surface) -> None:
    view, popup, *_ = make_popup(screen)
    heal, move = popup.buttons[0].rect.center, popup.buttons[1].rect.center

    with UpdateSpy(screen) as spy:
        updates = play(view, spy, [
            motion(heal),
            motion((heal[0] + 1, heal[1])),  # same button: nothing to redraw
            motion(move),
            motion((5, 5)),
        ])

    assert updates[1] == []
    assert not any(is_full_screen(rects, screen) for rects in updates)


def test_the_heal_closes_the_popup(screen: Surface) -> None:
    view, popup, on_heal, _, on_chosen = make_popup(screen)

    view.handle_event(click(popup.buttons[0].rect.center))

    on_heal.assert_called_once_with()
    on_chosen.assert_called_once_with()


def test_a_stat_closes_the_popup_unless_it_is_at_its_maximum(screen: Surface) -> None:
    view, popup, _, on_upgrade, on_chosen = make_popup(screen)
    move, attack = popup.buttons[1], popup.buttons[2]

    assert not attack.enabled  # already at 6
    view.handle_event(click(attack.rect.center))
    on_upgrade.assert_not_called()

    on_chosen.assert_not_called()

    view.handle_event(click(move.rect.center))
    on_upgrade.assert_called_once_with((1, 0, 0, 0))
    on_chosen.assert_called_once_with()


def test_a_dead_player_can_only_heal(screen: Surface) -> None:
    view, popup, _, on_upgrade, _ = make_popup(screen, hp=0)

    assert popup.buttons[0].enabled
    assert not any(button.enabled for button in popup.buttons[1:])
    view.handle_event(click(popup.buttons[1].rect.center))
    on_upgrade.assert_not_called()


def test_the_buttons_of_a_reward_chosen_by_the_bot_do_not_react(screen: Surface) -> None:
    driver = Mock(spec=BotDriver)
    driver.speed = Mock(delay_ms=700)
    driver.update.return_value = BotStep(BotStepKind.REWARD, RewardStatAction(0, defense=1))
    view, popup, on_heal, _, on_chosen = make_popup(screen, bot_driver=driver)

    view.handle_event(click(popup.buttons[0].rect.center))  # the buttons are for the bot

    on_heal.assert_not_called()
    on_chosen.assert_not_called()
