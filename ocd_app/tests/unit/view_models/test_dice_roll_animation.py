import pytest
from ocd_app.view_models import DiceRollAnimation as animation_module
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation

RESULTS: tuple[int, int, int] = (3, 6, 1)
INTERVAL: int = DiceRollAnimation.INTERVAL_MS
DURATION: int = DiceRollAnimation.DURATION_MS


class FixedRandint:
    """Replace random.randint: always return value (changed by the test)."""

    def __init__(self, value: int) -> None:
        self.value: int = value

    def __call__(self, low: int, high: int) -> int:
        return self.value


def test_the_dice_start_on_valid_faces() -> None:
    animation: DiceRollAnimation = DiceRollAnimation(RESULTS)
    assert len(animation.faces) == 3
    assert all(1 <= face <= 6 for face in animation.faces)
    assert not animation.finished


def test_the_faces_only_change_at_each_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    randint: FixedRandint = FixedRandint(1)
    monkeypatch.setattr(animation_module, "randint", randint)
    animation: DiceRollAnimation = DiceRollAnimation(RESULTS)
    randint.value = 2
    assert animation.advance(INTERVAL - 1) == []
    assert animation.advance(1) == [0, 1, 2]
    assert animation.faces == [2, 2, 2]


def test_a_new_face_equal_to_the_old_one_is_not_redrawn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(animation_module, "randint", FixedRandint(4))
    animation: DiceRollAnimation = DiceRollAnimation(RESULTS)
    assert animation.advance(INTERVAL) == []


def test_nothing_changes_without_time() -> None:
    assert DiceRollAnimation(RESULTS).advance(0) == []


def test_all_the_dice_stop_on_their_result_when_the_time_is_up() -> None:
    animation: DiceRollAnimation = DiceRollAnimation(RESULTS)
    animation.advance(DURATION - 1)
    assert not animation.finished
    animation.advance(1)
    assert animation.finished
    assert animation.faces == list(RESULTS)


def test_a_slow_frame_jumps_straight_to_the_results() -> None:
    animation: DiceRollAnimation = DiceRollAnimation(RESULTS)
    animation.advance(10 * DURATION)
    assert animation.finished
    assert animation.faces == list(RESULTS)


def test_a_finished_animation_changes_nothing() -> None:
    animation: DiceRollAnimation = DiceRollAnimation(RESULTS)
    animation.advance(DURATION)
    assert animation.advance(1000) == []
