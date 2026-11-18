from unittest.mock import Mock

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from pygame import Surface


def view_factory(adapts: bool) -> Mock:
    """A view factory whose views adapt (or not) to a new screen by themselves."""
    factory = Mock()
    factory.return_value.resize.return_value = adapts
    return factory


def test_a_view_that_adapts_is_kept_on_a_new_screen() -> None:
    factory = view_factory(adapts=True)
    navigation = NavigationManager(factory, Surface((600, 466)), Theme())
    view = navigation.current_view
    new_screen = Surface((800, 466))

    navigation.set_screen(new_screen)

    assert navigation.current_view is view
    view.resize.assert_called_once_with(new_screen)  # type: ignore[attr-defined]
    assert factory.call_count == 1


def test_a_view_that_does_not_adapt_is_created_again_on_the_new_screen() -> None:
    factory = view_factory(adapts=False)
    navigation = NavigationManager(factory, Surface((600, 466)), Theme())
    new_screen = Surface((800, 466))

    navigation.set_screen(new_screen)

    factory.assert_called_with(new_screen, navigation)
    assert factory.call_count == 2


def test_a_new_screen_recreates_the_last_view_opened() -> None:
    other = view_factory(adapts=False)
    navigation = NavigationManager(view_factory(adapts=False), Surface((600, 466)), Theme())
    navigation.goto(other)

    navigation.set_screen(Surface((800, 466)))

    assert other.call_count == 2


def test_later_views_are_created_on_the_new_screen() -> None:
    navigation = NavigationManager(view_factory(adapts=True), Surface((600, 466)), Theme())
    new_screen = Surface((800, 466))
    navigation.set_screen(new_screen)
    other = view_factory(adapts=False)

    navigation.goto(other)

    other.assert_called_once_with(new_screen, navigation)
