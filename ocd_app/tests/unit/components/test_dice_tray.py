from enum import Enum
from unittest.mock import MagicMock, Mock, call

import pygame
import pytest
from ocd_app.components import DiceTray as dice_tray_module
from ocd_app.components.DiceTray import DiceTray, TrayPhase
from ocd_app.components.Die import Die
from ocd_app.services.Themes import Theme
from pygame.rect import Rect
from pygame.surface import Surface

AREA = Rect(100, 40, 400, 180)
DIE_SIZE = 44
ROLLED = (4, 2, 6)


class Slot(Enum):
    MOVE = "move"
    ATTACK = "attack"
    DEFENSE = "defense"


class TrayFactory:
    """Build a tray with mocked assets, assignment, animation, and theme."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.animations: list[MagicMock] = []
        self.asset_manager = MagicMock()
        self.asset_manager.get.side_effect = self._asset
        assets = MagicMock()
        assets.instance.return_value = self.asset_manager
        monkeypatch.setattr(dice_tray_module, "AssetManager", assets)

        self.blank_assignment = assignment_mock((Die.BLANK, Die.BLANK, Die.BLANK))
        assignment_factory = Mock(return_value=self.blank_assignment)
        monkeypatch.setattr(
            dice_tray_module, "DiceAssignmentViewModel", assignment_factory
        )
        monkeypatch.setattr(dice_tray_module, "DiceRollAnimation", self._animation)

        self.theme = MagicMock(spec=Theme)
        self.theme.GRID = 8
        self.theme.FER_NOIR = (12, 13, 14)
        self.theme.GRIS_TEXTE = (20, 21, 22)
        font = MagicMock()
        font.render.return_value = Surface((20, 8))
        self.theme.get_font.return_value = font

    @staticmethod
    def _asset(name: str) -> Surface:
        colors = {
            "dice_black": (30, 30, 30),
            **{f"pips_{face}": (face, face, face) for face in range(1, 7)},
        }
        asset = Surface((DIE_SIZE, DIE_SIZE))
        asset.fill(colors[name])
        return asset

    def _animation(self, values: tuple[int, ...]) -> MagicMock:
        animation = MagicMock()
        animation.faces = [1, 2, 3]
        animation.finished = False
        animation.advance.return_value = []
        self.animations.append(animation)
        return animation

    def create(self) -> DiceTray:
        tray = DiceTray(AREA, self.theme, DIE_SIZE, "Dice")
        tray.set_layout(AREA, slot_rects(AREA))
        return tray

    def rolled(self, values: tuple[int, int, int] = ROLLED) -> DiceTray:
        tray = self.create()
        tray.start_roll(values, assignment_mock(values))
        animation = self.animations[-1]
        animation.faces = list(values)
        animation.finished = True
        tray.update(0)
        return tray


@pytest.fixture
def tray_factory(monkeypatch: pytest.MonkeyPatch) -> TrayFactory:
    return TrayFactory(monkeypatch)


def slot_rects(area: Rect) -> dict[Slot, Rect]:
    slots: dict[Slot, Rect] = {}
    for column, slot in enumerate(Slot):
        rect = Rect(0, 0, DIE_SIZE + 8, DIE_SIZE + 8)
        rect.center = (
            area.left + area.width * (column + 1) // 4,
            area.top + area.height // 2,
        )
        slots[slot] = rect
    return slots


def assignment_mock(values: tuple[int, int, int]) -> MagicMock:
    """Mock the assignment's small interface while retaining slot behavior."""
    assignment = MagicMock()
    assignment.dices = values
    slots: dict[Slot, int] = {}

    def slot_of(die: int) -> Slot | None:
        return next((slot for slot, placed in slots.items() if placed == die), None)

    def first_empty_slot(die: int) -> Slot | None:
        del die
        return next((slot for slot in Slot if slot not in slots), None)

    def assign(die: int, slot: Slot) -> None:
        previous = slot_of(die)
        other = slots.get(slot)
        slots.pop(previous, None)
        if other is not None and previous is not None:
            slots[previous] = other
        slots[slot] = die

    def unassign(die: int) -> None:
        placed = slot_of(die)
        if placed is not None:
            del slots[placed]

    assignment.slot_of.side_effect = slot_of
    assignment.first_empty_slot.side_effect = first_empty_slot
    assignment.assign.side_effect = assign
    assignment.unassign.side_effect = unassign
    return assignment


def event(
    event_type: int, position: tuple[int, int], button: int = 1
) -> pygame.event.Event:
    return pygame.event.Event(event_type, pos=position, button=button)


def press(tray: DiceTray, position: tuple[int, int], button: int = 1) -> list[Rect]:
    return tray.handle_event(event(pygame.MOUSEBUTTONDOWN, position, button))


def move(tray: DiceTray, position: tuple[int, int]) -> list[Rect]:
    return tray.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=position))


def release(tray: DiceTray, position: tuple[int, int], button: int = 1) -> list[Rect]:
    return tray.handle_event(event(pygame.MOUSEBUTTONUP, position, button))


def drag(
    tray: DiceTray,
    start: tuple[int, int],
    end: tuple[int, int],
    button: int = 1,
) -> list[Rect]:
    press(tray, start, button)
    move(tray, end)
    return release(tray, end, button)


def click(tray: DiceTray, position: tuple[int, int]) -> list[Rect]:
    press(tray, position)
    return release(tray, position)


def test_initializes_dice_and_loads_assets_through_mock(
    tray_factory: TrayFactory,
) -> None:
    tray = tray_factory.create()

    assert tray.phase is TrayPhase.WAITING
    assert [die.value for die in tray.dice] == [Die.BLANK] * 3
    assert [die.rect.center for die in tray.dice] == tray.homes
    assert tray_factory.asset_manager.get.call_args_list == [
        call("dice_black"),
        *(call(f"pips_{face}") for face in range(1, 7)),
    ]


def test_drop_assigns_die_to_the_chosen_slot(tray_factory: TrayFactory) -> None:
    tray = tray_factory.rolled()
    assignment = tray.assignment
    assert assignment is not None
    slot = Slot.ATTACK

    press(tray, tray.homes[1])
    dirty = move(tray, tray.slot_rects[slot].center)
    release(tray, tray.slot_rects[slot].center)

    assignment.assign.assert_called_once_with(1, slot)
    assert tray.dice[1].rect.center == tray.slot_rects[slot].center
    assert dirty


def test_click_assigns_then_unassigns_die(tray_factory: TrayFactory) -> None:
    tray = tray_factory.rolled()
    assignment = tray.assignment
    assert assignment is not None

    click(tray, tray.homes[0])
    assert assignment.assign.call_args_list == [call(0, Slot.MOVE)]
    assert tray.dice[0].rect.center == tray.slot_rects[Slot.MOVE].center

    click(tray, tray.slot_rects[Slot.MOVE].center)
    assignment.unassign.assert_called_once_with(0)
    assert tray.dice[0].rect.center == tray.homes[0]


def test_dropping_outside_slots_unassigns_die(tray_factory: TrayFactory) -> None:
    tray = tray_factory.rolled()
    assignment = tray.assignment
    assert assignment is not None
    drag(tray, tray.homes[0], tray.slot_rects[Slot.MOVE].center)

    drag(tray, tray.slot_rects[Slot.MOVE].center, (AREA.right + 20, AREA.bottom + 20))

    assert assignment.unassign.call_args_list == [call(0)]
    assert tray.dice[0].rect.center == tray.homes[0]


def test_dropping_on_occupied_slot_delegates_swap_to_assignment(
    tray_factory: TrayFactory,
) -> None:
    tray = tray_factory.rolled()
    assignment = tray.assignment
    assert assignment is not None
    drag(tray, tray.homes[0], tray.slot_rects[Slot.MOVE].center)

    dirty = drag(
        tray,
        tray.homes[1],
        tray.slot_rects[Slot.MOVE].center,
    )

    assignment.assign.assert_any_call(1, Slot.MOVE)
    assert tray.dice[0].rect.center == tray.homes[0]
    assert tray.dice[1].rect.center == tray.slot_rects[Slot.MOVE].center
    assert dirty


def test_right_click_does_not_drag(tray_factory: TrayFactory) -> None:
    tray = tray_factory.rolled()

    drag(tray, tray.homes[0], tray.slot_rects[Slot.MOVE].center, button=3)

    assert not tray.dragging
    assert tray.dice[0].rect.center == tray.homes[0]


def test_hidden_or_inactive_tray_ignores_mouse_events(
    tray_factory: TrayFactory,
) -> None:
    tray = tray_factory.create()
    tray.visible = False

    assert press(tray, tray.homes[0]) == []
    assert not tray.dragging

    tray.visible = True
    assert press(tray, tray.homes[0]) == []
    assert not tray.dragging


def test_animation_ignores_mouse_until_roll_finishes(
    tray_factory: TrayFactory,
) -> None:
    tray = tray_factory.create()
    tray.start_roll(ROLLED, assignment_mock(ROLLED))

    assert press(tray, tray.homes[0]) == []
    assert not tray.dragging


def test_animation_updates_only_changed_faces(tray_factory: TrayFactory) -> None:
    tray = tray_factory.create()
    tray.start_roll(ROLLED, assignment_mock(ROLLED))
    animation = tray_factory.animations[-1]
    animation.faces = [1, 5, 3]
    animation.advance.return_value = [1]

    assert tray.update(80) == [tray.dice[1].rect]
    assert [die.face for die in tray.dice] == [1, 5, 3]
    animation.advance.assert_called_once_with(80)


def test_finishing_animation_enables_assignment_interaction(
    tray_factory: TrayFactory,
) -> None:
    tray = tray_factory.create()
    tray.start_roll(ROLLED, assignment_mock(ROLLED))
    animation = tray_factory.animations[-1]
    animation.faces = list(ROLLED)
    animation.finished = True
    animation.advance.return_value = [0, 1, 2]

    dirty = tray.update(1000)

    assert tray.phase is TrayPhase.PLACING
    assert tray.animation is None
    assert [die.face for die in tray.dice] == list(ROLLED)
    assert dirty == [die.rect for die in tray.dice]
    assert click(tray, tray.homes[0])
    assert tray.assignment is not None
    tray.assignment.assign.assert_called_once_with(0, Slot.MOVE)


def test_layout_change_repositions_existing_assignments(
    tray_factory: TrayFactory,
) -> None:
    tray = tray_factory.rolled()
    assignment = tray.assignment
    assert assignment is not None
    assignment.assign(0, Slot.MOVE)
    moved_area = AREA.move(30, 10)
    moved_slots = slot_rects(moved_area)

    tray.set_layout(moved_area, moved_slots)

    assert tray.area == moved_area
    assert tray.dice[0].rect.center == moved_slots[Slot.MOVE].center
    assert tray.dice[1].rect.center == tray.homes[1]


def test_draw_renders_background_label_and_unassigned_dice(
    tray_factory: TrayFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tray = tray_factory.rolled()
    assignment = tray.assignment
    assert assignment is not None
    assignment.assign(1, Slot.ATTACK)
    tray.dice[1].rect.center = tray.slot_rects[Slot.ATTACK].center
    draw_die = Mock()
    monkeypatch.setattr(tray, "_draw_die", draw_die)
    surface = Surface((600, 300))

    tray.draw(surface)

    assert surface.get_at(tray.area.topleft)[:3] == tray.theme.FER_NOIR
    assert tray.theme.get_font.return_value.render.call_args.args[0] == "Dice"
    assert [call.args[1] for call in draw_die.call_args_list] == [
        tray.dice[0],
        tray.dice[2],
    ]


def test_dragged_die_is_drawn_last(
    tray_factory: TrayFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    tray = tray_factory.rolled()
    press(tray, tray.homes[1])
    draw_die = Mock()
    monkeypatch.setattr(tray, "_draw_die", draw_die)

    tray.draw(Surface((600, 300)))

    assert [call.args[1] for call in draw_die.call_args_list] == [
        tray.dice[0],
        tray.dice[2],
        tray.dice[1],
    ]


def test_dirty_rects_cover_old_and_new_positions(tray_factory: TrayFactory) -> None:
    tray = tray_factory.rolled()
    old_rect = tray.dice[0].rect.copy()
    press(tray, tray.homes[0])
    new_position = (tray.homes[0][0] + 20, tray.homes[0][1] + 20)

    dirty = move(tray, new_position)

    assert dirty == [old_rect.union(tray.dice[0].rect)]


def test_update_without_active_animation_returns_no_dirty_rects(
    tray_factory: TrayFactory,
) -> None:
    assert tray_factory.create().update(1000) == []
