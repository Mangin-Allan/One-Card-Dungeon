from itertools import pairwise
from random import Random

from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation

RESULTS: tuple[int, int, int] = (3, 6, 1)
END_MS: int = DiceRollAnimation.FIRST_STOP_MS + 2 * DiceRollAnimation.STOP_GAP_MS


def make_animation(seed: int = 0) -> DiceRollAnimation:
    return DiceRollAnimation(RESULTS, Random(seed))


def test_faces_start_random_and_valid() -> None:
    animation: DiceRollAnimation = make_animation()
    assert len(animation.faces) == 3
    assert all(1 <= face <= 6 for face in animation.faces)
    assert not animation.finished


class SameNumberRandom(Random):
    """A generator that always gives the lowest possible number."""

    def randint(self, a: int, b: int) -> int:
        return a


def test_a_face_never_shows_twice_in_a_row() -> None:
    # Even when the generator always gives the same number, every tick shows another face.
    animation: DiceRollAnimation = DiceRollAnimation(RESULTS, SameNumberRandom())
    change_times: list[int] = []
    for time_ms in range(1, DiceRollAnimation.FIRST_STOP_MS):
        if 0 in animation.advance(1):
            change_times.append(time_ms)
    assert change_times[0] == DiceRollAnimation.FAST_INTERVAL_MS
    assert all(later - earlier <= DiceRollAnimation.SLOW_INTERVAL_MS for earlier, later in pairwise(change_times))


def test_nothing_changes_without_time() -> None:
    assert make_animation().advance(0) == []


def test_only_the_dice_whose_face_changed_are_returned() -> None:
    animation: DiceRollAnimation = make_animation()
    before: list[int] = list(animation.faces)
    changed: list[int] = animation.advance(DiceRollAnimation.FAST_INTERVAL_MS)
    assert changed == [die for die in range(3) if animation.faces[die] != before[die]]


def test_the_dice_stop_one_after_the_other_on_their_result() -> None:
    animation: DiceRollAnimation = make_animation()
    animation.advance(DiceRollAnimation.FIRST_STOP_MS)
    assert animation.is_stopped(0)
    assert animation.faces[0] == RESULTS[0]
    assert not animation.is_stopped(1)
    animation.advance(DiceRollAnimation.STOP_GAP_MS)
    assert animation.is_stopped(1)
    assert not animation.is_stopped(2)
    animation.advance(DiceRollAnimation.STOP_GAP_MS)
    assert animation.finished
    assert animation.faces == list(RESULTS)


def test_a_slow_frame_jumps_straight_to_the_results() -> None:
    animation: DiceRollAnimation = make_animation()
    animation.advance(10 * END_MS)
    assert animation.finished
    assert animation.faces == list(RESULTS)


def test_a_finished_animation_changes_nothing() -> None:
    animation: DiceRollAnimation = make_animation()
    animation.advance(END_MS)
    assert animation.advance(1000) == []


def test_the_faces_scroll_slower_and_slower() -> None:
    animation: DiceRollAnimation = make_animation()
    change_times: list[int] = []
    for time_ms in range(1, DiceRollAnimation.FIRST_STOP_MS):
        if 0 in animation.advance(1):
            change_times.append(time_ms)
    gaps: list[int] = [later - earlier for earlier, later in pairwise(change_times)]
    assert gaps == sorted(gaps)
    assert gaps[0] < gaps[-1]
