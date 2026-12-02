import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from ocd_app.components.DiceTray import DiceTray, TrayPhase
from ocd_app.components.Die import Die
from ocd_app.services.Themes import Theme
from ocd_app.view_models import DiceRollAnimation as animation_module
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.DiceSlot import DiceSlot

AREA: pygame.Rect = pygame.Rect(0, 0, 400, 400)
ROLLED: tuple[int, int, int] = (4, 2, 6)
ANIMATION_MS: int = DiceRollAnimation.DURATION_MS


class FixedRandint:
    """Replace random.randint: always return value (changed by the test)."""

    def __init__(self, value: int) -> None:
        self.value: int = value

    def __call__(self, low: int, high: int) -> int:
        return self.value


def new_tray(
    validated: list[tuple[int, int, int]] | None = None, rolls: list[int] | None = None
) -> DiceTray:
    """A tray before the roll. rolls counts the calls to on_roll."""
    validated_list: list[tuple[int, int, int]] = validated if validated is not None else []
    roll_calls: list[int] = rolls if rolls is not None else []

    def roll() -> tuple[int, int, int]:
        roll_calls.append(1)
        return ROLLED

    return DiceTray(AREA, Theme(), roll, validated_list.append)


def make_tray(validated: list[tuple[int, int, int]] | None = None) -> DiceTray:
    """A tray rolled and animated: the dice can be dragged."""
    tray: DiceTray = new_tray(validated)
    click(tray, tray.roll_button.rect.center)
    tray.update(ANIMATION_MS)
    return tray


def click(tray: DiceTray, position: tuple[int, int]) -> None:
    tray.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1))
    tray.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=position, button=1))


@pytest.fixture(autouse=True)
def translations(i18n_service: object) -> None:
    """Provide in-memory labels for the component's buttons."""


def fill_slots(tray: DiceTray) -> None:
    drag(tray, tray.homes[2], tray.slot_rects[DiceSlot.MOVE].center)
    drag(tray, tray.homes[0], tray.slot_rects[DiceSlot.ATTACK].center)
    drag(tray, tray.homes[1], tray.slot_rects[DiceSlot.DEFENSE].center)


def drag(tray: DiceTray, start: tuple[int, int], end: tuple[int, int], button: int = 1) -> None:
    tray.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=start, button=button))
    tray.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=end, rel=(0, 0), buttons=(1, 0, 0)))
    tray.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=end, button=button))


def test_dice_spawn_in_the_tray_with_their_values() -> None:
    tray: DiceTray = make_tray()
    assert [die.value for die in tray.dice] == [4, 2, 6]
    assert all(die.rect.center == home for die, home in zip(tray.dice, tray.homes, strict=True))
    assert all(AREA.contains(die.rect) for die in tray.dice)


def test_dropping_a_die_on_a_slot_assigns_it() -> None:
    tray: DiceTray = make_tray()
    slot_center: tuple[int, int] = tray.slot_rects[DiceSlot.ATTACK].center
    drag(tray, tray.homes[1], slot_center)
    assert tray.view_model.die_in(DiceSlot.ATTACK) == 1
    assert tray.dice[1].rect.center == slot_center


def test_clicking_a_die_assigns_it_to_the_first_empty_slot() -> None:
    tray: DiceTray = make_tray()
    click(tray, tray.homes[0])
    assert tray.view_model.die_in(DiceSlot.MOVE) == 0
    assert tray.dice[0].rect.center == tray.slot_rects[DiceSlot.MOVE].center

    click(tray, tray.homes[1])
    assert tray.view_model.die_in(DiceSlot.ATTACK) == 1


def test_clicking_an_assigned_die_returns_it_to_its_home() -> None:
    tray: DiceTray = make_tray()
    click(tray, tray.homes[0])
    click(tray, tray.slot_rects[DiceSlot.MOVE].center)

    assert tray.view_model.slot_of(0) is None
    assert tray.dice[0].rect.center == tray.homes[0]


def test_dropping_a_die_outside_the_slots_sends_it_back_home() -> None:
    tray: DiceTray = make_tray()
    drag(tray, tray.homes[0], tray.slot_rects[DiceSlot.MOVE].center)
    drag(tray, tray.slot_rects[DiceSlot.MOVE].center, (5, 195))
    assert tray.view_model.slot_of(0) is None
    assert tray.dice[0].rect.center == tray.homes[0]


def test_dropping_on_an_occupied_slot_swaps_the_dice_on_screen() -> None:
    tray: DiceTray = make_tray()
    move: tuple[int, int] = tray.slot_rects[DiceSlot.MOVE].center
    attack: tuple[int, int] = tray.slot_rects[DiceSlot.ATTACK].center
    drag(tray, tray.homes[0], move)
    drag(tray, tray.homes[1], attack)
    drag(tray, attack, move)
    assert tray.dice[1].rect.center == move
    assert tray.dice[0].rect.center == attack


def test_right_click_does_not_drag() -> None:
    tray: DiceTray = make_tray()
    drag(tray, tray.homes[0], tray.slot_rects[DiceSlot.MOVE].center, button=3)
    assert tray.view_model.slot_of(0) is None
    assert tray.dice[0].rect.center == tray.homes[0]


def test_validate_does_nothing_while_a_slot_is_empty() -> None:
    validated: list[tuple[int, int, int]] = []
    tray: DiceTray = make_tray(validated)
    drag(tray, tray.homes[0], tray.slot_rects[DiceSlot.MOVE].center)
    click(tray, tray.validate_button.rect.center)
    assert validated == []


def test_validate_sends_the_move_attack_defense_indices() -> None:
    validated: list[tuple[int, int, int]] = []
    tray: DiceTray = make_tray(validated)
    fill_slots(tray)
    click(tray, tray.validate_button.rect.center)
    assert validated == [(2, 0, 1)]


def test_validate_is_disabled_again_when_a_die_leaves_its_slot() -> None:
    validated: list[tuple[int, int, int]] = []
    tray: DiceTray = make_tray(validated)
    fill_slots(tray)
    drag(tray, tray.slot_rects[DiceSlot.MOVE].center, tray.homes[2])
    click(tray, tray.validate_button.rect.center)
    assert validated == []


def press(tray: DiceTray, position: tuple[int, int]) -> list[pygame.Rect]:
    return tray.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1))


def move(tray: DiceTray, position: tuple[int, int]) -> list[pygame.Rect]:
    return tray.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=position, rel=(0, 0), buttons=(1, 0, 0)))


def release(tray: DiceTray, position: tuple[int, int]) -> list[pygame.Rect]:
    return tray.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=position, button=1))


def covers(dirty: list[pygame.Rect], rect: pygame.Rect) -> bool:
    return any(area.contains(rect) for area in dirty)


def test_nothing_to_redraw_when_no_die_moves() -> None:
    tray: DiceTray = make_tray()
    assert move(tray, (5, 5)) == []


def test_dragging_redraws_only_the_old_and_new_die_position() -> None:
    tray: DiceTray = make_tray()
    old: pygame.Rect = tray.dice[0].rect.copy()
    press(tray, tray.homes[0])
    assert move(tray, (old.centerx + 10, old.centery + 30)) == [old.union(tray.dice[0].rect)]


def test_drop_redraws_where_the_die_was_released_and_where_it_lands() -> None:
    tray: DiceTray = make_tray()
    slot: pygame.Rect = tray.slot_rects[DiceSlot.MOVE]
    press(tray, tray.homes[0])
    move(tray, (slot.centerx + 5, slot.centery + 5))
    released: pygame.Rect = tray.dice[0].rect.copy()
    dirty: list[pygame.Rect] = release(tray, (slot.centerx + 5, slot.centery + 5))
    assert covers(dirty, released)
    assert covers(dirty, tray.dice[0].rect)


def test_swap_also_redraws_the_other_die() -> None:
    tray: DiceTray = make_tray()
    move_center: tuple[int, int] = tray.slot_rects[DiceSlot.MOVE].center
    attack_center: tuple[int, int] = tray.slot_rects[DiceSlot.ATTACK].center
    drag(tray, tray.homes[0], move_center)
    drag(tray, tray.homes[1], attack_center)
    old_other: pygame.Rect = tray.dice[0].rect.copy()
    press(tray, attack_center)
    move(tray, move_center)
    dirty: list[pygame.Rect] = release(tray, move_center)
    assert covers(dirty, old_other)
    assert covers(dirty, tray.dice[0].rect)


def test_filling_the_last_slot_redraws_the_validate_button() -> None:
    tray: DiceTray = make_tray()
    drag(tray, tray.homes[2], tray.slot_rects[DiceSlot.MOVE].center)
    drag(tray, tray.homes[0], tray.slot_rects[DiceSlot.ATTACK].center)
    press(tray, tray.homes[1])
    move(tray, tray.slot_rects[DiceSlot.DEFENSE].center)
    dirty: list[pygame.Rect] = release(tray, tray.slot_rects[DiceSlot.DEFENSE].center)
    assert covers(dirty, tray.validate_button.rect)


# --- roll and animation ---------------------------------------------------------


def test_dice_are_blank_and_cannot_be_dragged_before_the_roll() -> None:
    tray: DiceTray = new_tray()
    assert tray.phase is TrayPhase.WAITING
    assert all(die.face == Die.BLANK for die in tray.dice)
    drag(tray, tray.homes[0], tray.slot_rects[DiceSlot.MOVE].center)
    assert tray.dice[0].rect.center == tray.homes[0]


def test_roll_dice_rolls_at_once_and_starts_the_animation() -> None:
    rolls: list[int] = []
    tray: DiceTray = new_tray(rolls=rolls)
    dirty: list[pygame.Rect] = press(tray, tray.roll_button.rect.center)
    assert rolls == [1]
    assert tray.phase is TrayPhase.ROLLING
    assert tray.view_model.dices == ROLLED
    assert all(covers(dirty, die.rect) for die in tray.dice)
    assert covers(dirty, tray.validate_button.rect)


def test_nothing_reacts_while_the_dice_roll() -> None:
    rolls: list[int] = []
    tray: DiceTray = new_tray(rolls=rolls)
    click(tray, tray.roll_button.rect.center)
    assert press(tray, tray.roll_button.rect.center) == []
    drag(tray, tray.homes[0], tray.slot_rects[DiceSlot.MOVE].center)
    assert rolls == [1]
    assert tray.dice[0].rect.center == tray.homes[0]


def test_update_redraws_only_the_dice_whose_face_changed(monkeypatch: pytest.MonkeyPatch) -> None:
    randint: FixedRandint = FixedRandint(1)
    monkeypatch.setattr(animation_module, "randint", randint)
    tray: DiceTray = new_tray()
    click(tray, tray.roll_button.rect.center)
    assert tray.update(0) == []
    randint.value = 5
    assert tray.update(DiceRollAnimation.INTERVAL_MS - 1) == []  # same faces until the interval
    assert tray.update(1) == [die.rect for die in tray.dice]  # every die shows 5
    assert tray.update(DiceRollAnimation.INTERVAL_MS) == []  # 5 again: nothing to redraw


def test_the_dice_stop_on_the_rolled_values_then_can_be_dragged() -> None:
    tray: DiceTray = new_tray()
    click(tray, tray.roll_button.rect.center)
    tray.update(ANIMATION_MS - 1)
    assert tray.phase is TrayPhase.ROLLING
    tray.update(1)
    assert tray.phase is TrayPhase.PLACING
    assert [die.face for die in tray.dice] == list(ROLLED)
    assert tray.update(100) == []
    drag(tray, tray.homes[0], tray.slot_rects[DiceSlot.MOVE].center)
    assert tray.view_model.die_in(DiceSlot.MOVE) == 0


def test_update_does_nothing_before_the_roll() -> None:
    assert new_tray().update(1000) == []
