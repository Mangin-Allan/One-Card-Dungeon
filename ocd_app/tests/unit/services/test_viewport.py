from ocd_app.services.Viewport import Viewport
from pygame import Rect

LOGICAL = (600, 466)


def test_window_of_the_logical_size_is_filled() -> None:
    assert Viewport(LOGICAL).fit((600, 466)) == Rect(0, 0, 600, 466)


def test_bigger_window_with_the_same_ratio_is_filled() -> None:
    assert Viewport(LOGICAL).fit((1200, 932)) == Rect(0, 0, 1200, 932)


def test_wider_window_gets_bars_on_the_sides() -> None:
    assert Viewport(LOGICAL).fit((1600, 932)) == Rect(200, 0, 1200, 932)


def test_taller_window_gets_bars_on_top_and_bottom() -> None:
    assert Viewport(LOGICAL).fit((600, 900)) == Rect(0, 217, 600, 466)


def test_window_point_is_mapped_to_the_logical_canvas() -> None:
    viewport = Viewport(LOGICAL)
    viewport.fit((1600, 932))

    assert viewport.to_logical((200 + 20, 40)) == (10, 20)


def test_point_in_the_bars_is_outside_the_canvas() -> None:
    viewport = Viewport(LOGICAL)
    viewport.fit((1600, 932))

    x, _ = viewport.to_logical((10, 40))

    assert x < 0


def test_logical_rect_is_covered_by_its_window_rect() -> None:
    viewport = Viewport(LOGICAL)
    viewport.fit((1600, 932))

    assert viewport.to_window(Rect(10, 20, 30, 40)) == Rect(220, 40, 60, 80)


def test_window_rect_never_misses_a_pixel_with_a_fractional_scale() -> None:
    viewport = Viewport(LOGICAL)
    viewport.fit((900, 699))  # scale 1.5

    window_rect = viewport.to_window(Rect(1, 1, 1, 1))

    assert window_rect.left <= 1 and window_rect.right >= 3


def test_too_small_window_is_raised_to_the_minimum() -> None:
    assert Viewport(LOGICAL).clamp_window((300, 700)) == (600, 700)
