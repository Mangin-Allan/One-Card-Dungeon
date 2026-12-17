from unittest.mock import Mock

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from pygame import Surface


def test_the_view_is_kept_and_laid_out_again_on_a_new_screen() -> None:
    factory = Mock()
    navigation = NavigationManager(factory, Surface((600, 466)), Theme())
    view = navigation.current_view
    new_screen = Surface((800, 466))

    navigation.set_screen(new_screen)

    assert navigation.current_view is view
    view.resize.assert_called_once_with(new_screen)  # type: ignore[attr-defined]
    assert factory.call_count == 1


def test_later_views_are_created_on_the_new_screen() -> None:
    navigation = NavigationManager(Mock(), Surface((600, 466)), Theme())
    new_screen = Surface((800, 466))
    navigation.set_screen(new_screen)
    other = Mock()

    navigation.goto(other)

    other.assert_called_once_with(new_screen, navigation)
