from unittest.mock import Mock

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from pygame import Surface


def test_a_new_screen_creates_the_current_view_again_on_it() -> None:
    factory = Mock()
    navigation = NavigationManager(factory, Surface((600, 466)), Theme())
    new_screen = Surface((800, 466))

    navigation.set_screen(new_screen)

    factory.assert_called_with(new_screen, navigation)
    assert navigation.current_view is factory.return_value


def test_a_new_screen_recreates_the_last_view_opened() -> None:
    other = Mock()
    navigation = NavigationManager(Mock(), Surface((600, 466)), Theme())
    navigation.goto(other)

    navigation.set_screen(Surface((800, 466)))

    assert other.call_count == 2
