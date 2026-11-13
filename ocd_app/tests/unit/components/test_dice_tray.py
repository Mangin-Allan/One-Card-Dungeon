import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
from ocd_app.components.DiceTray import DiceTray
from ocd_app.services.Themes import Theme
from ocd_app.view_models.DiceAssignmentViewModel import DiceSlot

AREA: pygame.Rect = pygame.Rect(0, 0, 400, 400)


def make_tray(validated: list[tuple[int, int, int]] | None = None) -> DiceTray:
    if validated is None:
        validated = []
    return DiceTray((4, 2, 6), AREA, Theme(), validated.append)


def click(tray: DiceTray, position: tuple[int, int]) -> None:
    tray.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1))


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
