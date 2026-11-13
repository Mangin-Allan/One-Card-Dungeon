import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from ocd_app.components.Die import Die

HOME: tuple[int, int] = (100, 100)


def test_die_spawns_at_its_home() -> None:
    die: Die = Die(4, HOME)
    assert die.rect.center == HOME
    assert not die.dragging


def test_dragged_die_keeps_the_grab_offset() -> None:
    die: Die = Die(4, HOME)
    die.grab((110, 105))
    die.drag_to((210, 305))
    assert die.dragging
    assert die.rect.center == (200, 300)


def test_released_die_stops_following_the_mouse() -> None:
    die: Die = Die(4, HOME)
    die.grab(HOME)
    die.release()
    die.drag_to((300, 300))
    assert die.rect.center == HOME
