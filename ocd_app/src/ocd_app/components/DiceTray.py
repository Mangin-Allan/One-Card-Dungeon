"""Render and handle the dice tray in the game view."""

from enum import Enum

import pygame
from ocd_app.components.Die import Die
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.Themes import Theme
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.DiceSlot import DiceSlot
from pygame.rect import Rect
from pygame.surface import Surface


class TrayPhase(Enum):
    """What the tray is doing."""

    WAITING = "waiting"  # dice are waiting to be rolled
    ROLLING = "rolling"  # the faces scroll, nothing reacts to the mouse
    PLACING = "placing"  # the dice can be assigned to stat slots


class DiceTray:
    """
    Render and handle the dice, their animation, and their assignment to stat slots.

    GameView owns the action buttons and stat slots. This component handles dice rendering,
    animation, and drag-and-drop to those slots.

    Attributes:
        phase (TrayPhase): What the tray is doing.
        view_model (DiceAssignmentViewModel): Which die is in which slot.
        animation (DiceRollAnimation | None): The rolling animation, None before the roll.
        homes (list[tuple[int, int]]): The spawn position (center) of each die.
        slot_rects (dict[DiceSlot, Rect]): The position and the size of each slot.
        dice (list[Die]): The dice, in the order of player.dices.
        theme (Theme): The colors to draw with.
    Methods:
        handle_event(self, event: pygame.event.Event) -> list[Rect]:
            Click or drag the dice, get the areas to redraw.
        update(self, dt_ms: int) -> list[Rect]:
            Move the rolling animation forward, get the areas to redraw.
        draw_background(self, surface: Surface) -> None:
            Render the tray background.
        draw(self, surface: Surface) -> None:
            Render the tray and dice.
    """

    def __init__(
        self,
        area: Rect,
        theme: Theme,
        die_size: int,
        title: str,
    ) -> None:
        """
        Create the tray used by GameView.

        Args:
            area (Rect): The part of the screen given to the tray.
            theme (Theme): The colors to draw with.
            die_size (int): The side of a die.
            title (str): The label drawn above the dice in the game screen.
        """
        self.theme: Theme = theme
        self.area: Rect = area.copy()
        self.visible: bool = True
        self.title: str = title
        self.die_size: int = die_size
        self.phase: TrayPhase = TrayPhase.WAITING
        self.view_model: DiceAssignmentViewModel = DiceAssignmentViewModel(
            (Die.BLANK, Die.BLANK, Die.BLANK)
        )
        self._assignment_active: bool = False
        self.animation: DiceRollAnimation | None = None
        gap = 8
        total_width = 3 * die_size + 2 * gap
        start_x = area.centerx - total_width // 2
        top = area.top + 24
        self.homes: list[tuple[int, int]] = [
            (
                start_x + index * (die_size + gap) + die_size // 2,
                top + die_size // 2,
            )
            for index in range(3)
        ]
        self.slot_rects: dict[DiceSlot, Rect] = {}
        self.dice: list[Die] = [Die(Die.BLANK, home, die_size) for home in self.homes]
        self._dragged: int | None = None
        self._drag_start_pos: tuple[int, int] = (0, 0)
        self._drag_moved: bool = False

        self._dice_assets: dict[int, Surface] = {}
        asset_manager = AssetManager.instance()
        for value, name in [
            (0, "dice_black"),
            *((n, f"pips_{n}") for n in range(1, 7)),
        ]:
            asset = asset_manager.get(name)
            if asset is None:
                raise FileNotFoundError(f"Asset '{name}' was not found.")
            self._dice_assets[value] = pygame.transform.scale(
                asset, (die_size, die_size)
            )

    @property
    def assignment(self) -> DiceAssignmentViewModel | None:
        """The assignment being edited, or None when the game is outside that phase."""
        return self.view_model if self._assignment_active else None

    @property
    def dragging(self) -> bool:
        """Whether the player is currently dragging a die."""
        return self._dragged is not None

    @property
    def dragged_index(self) -> int | None:
        """The index of the die currently being dragged, if any."""
        return self._dragged

    @property
    def is_animating(self) -> bool:
        """Whether the dice are currently rolling."""
        return self.phase is TrayPhase.ROLLING

    def set_layout(self, area: Rect, slot_rects: dict[DiceSlot, Rect]) -> None:
        """Update the screen-space layout used by a game view."""
        gap = 8
        total_width = len(self.dice) * self.die_size + (len(self.dice) - 1) * gap
        start_x = area.centerx - total_width // 2
        top = area.top + 24
        homes = [
            (
                start_x + index * (self.die_size + gap) + self.die_size // 2,
                top + self.die_size // 2,
            )
            for index in range(len(self.dice))
        ]
        if self.area == area and self.homes == homes and self.slot_rects == slot_rects:
            return
        self.area = area.copy()
        self.homes = homes
        self.slot_rects = {slot: rect.copy() for slot, rect in slot_rects.items()}
        self._position_dice()

    def set_assignment(self, assignment: DiceAssignmentViewModel | None) -> None:
        """Set the assignment being edited by the game view."""
        self._assignment_active = assignment is not None
        if assignment is not None:
            self.view_model = assignment
        self._position_dice()
        if self.animation is None:
            self.phase = (
                TrayPhase.PLACING if assignment is not None else TrayPhase.WAITING
            )

    def set_values(self, values: tuple[int, ...]) -> None:
        """Set the faces shown before the next roll starts."""
        if self.animation is not None:
            return
        for die, value in zip(self.dice, values, strict=True):
            die.value = value
            die.face = value

    def start_roll(
        self, values: tuple[int, ...], assignment: DiceAssignmentViewModel
    ) -> None:
        """Start the game-view roll animation for an already rolled set of dice."""
        self.set_assignment(assignment)
        self.animation = DiceRollAnimation(values)
        for die, value, face in zip(
            self.dice, values, self.animation.faces, strict=True
        ):
            die.value = value
            die.face = face
        self.phase = TrayPhase.ROLLING

    def handle_event(self, event: pygame.event.Event) -> list[Rect]:
        """
        Roll the dice, grab a die or click Validate on a left click, move the die with the mouse,
        drop it on release. Nothing reacts while the dice roll.

        Args:
            event (pygame.event.Event): The event to handle.

        Returns:
            list[Rect]: The areas to redraw (old and new position of each moved die, the dice
                and the button when the roll starts, the button when its state changes),
                empty if nothing changed.
        """
        if (
            not self.visible
            or self.assignment is None
            or self.phase is TrayPhase.ROLLING
        ):
            return []
        before: list[Rect] = [die.rect.copy() for die in self.dice]
        self._apply(event)

        dirty: list[Rect] = [
            old.union(die.rect)
            for old, die in zip(before, self.dice, strict=True)
            if old != die.rect
        ]
        return dirty

    def update(self, dt_ms: int) -> list[Rect]:
        """
        Move the rolling animation forward. Call it once per frame.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.

        Returns:
            list[Rect]: The dice whose face changed, empty when the dice do not roll.
        """
        if self.phase is not TrayPhase.ROLLING or self.animation is None:
            return []
        changed: list[int] = self.animation.advance(dt_ms)
        index: int
        for index in changed:
            self.dice[index].face = self.animation.faces[index]
        if self.animation.finished:
            self.animation = None
            self.phase = TrayPhase.PLACING
        return [self.dice[index].rect.copy() for index in changed]

    def draw_background(self, surface: Surface) -> None:
        """
        Render the tray background behind the dice.

        Args:
            surface (Surface): The surface on which the tray is drawn.
        """
        pygame.draw.rect(surface, self.theme.FER_NOIR, self.area)

    def draw(self, surface: Surface) -> None:
        """
        Render the tray label and dice. The dragged die is drawn last.

        Args:
            surface (Surface): The surface on which the tray is drawn.
        """
        if not self.visible:
            return
        self.draw_background(surface)
        if self.title:
            title = self.theme.get_font(self.theme.GRID * 2).render(
                self.title, False, self.theme.GRIS_TEXTE
            )
            surface.blit(
                title, title.get_rect(midtop=(self.area.centerx, self.area.top + 6))
            )
        for index, die in enumerate(self.dice):
            if (
                self.assignment is not None
                and self.assignment.slot_of(index) is not None
            ):
                continue
            if index != self._dragged:
                self._draw_die(surface, die)
        if self._dragged is not None:
            self._draw_die(surface, self.dice[self._dragged])

    def _draw_die(self, surface: Surface, die: Die) -> None:
        surface.blit(self._dice_assets[0], die.rect)
        if die.face:
            surface.blit(self._dice_assets[die.face], die.rect)

    def _position_dice(self) -> None:
        assignment = self.assignment
        for index, die in enumerate(self.dice):
            slot = assignment.slot_of(index) if assignment is not None else None
            rect = self.slot_rects.get(slot) if slot is not None else None
            die.rect.center = rect.center if rect is not None else self.homes[index]
            die.release()
        self._dragged = None
        self._drag_moved = False

    def _apply(self, event: pygame.event.Event) -> None:
        """
        Update the dice for an event.

        Args:
            event (pygame.event.Event): The event to handle.
        """
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            index: int
            die: Die
            for index, die in enumerate(self.dice):
                if die.contains(event.pos):
                    die.grab(event.pos)
                    die.rect.center = event.pos
                    die.grab(event.pos)
                    self._dragged = index
                    self._drag_start_pos = event.pos
                    self._drag_moved = False
                    return
        elif event.type == pygame.MOUSEMOTION and self._dragged is not None:
            if event.pos != self._drag_start_pos:
                self._drag_moved = True
            self.dice[self._dragged].drag_to(event.pos)
        elif (
            event.type == pygame.MOUSEBUTTONUP
            and event.button == 1
            and self._dragged is not None
        ):
            clicked = not self._drag_moved and event.pos == self._drag_start_pos
            self._drop(self._dragged, event.pos, clicked)
            self._dragged = None
            self._drag_moved = False

    def _drop(
        self, index: int, position: tuple[int, int], clicked: bool = False
    ) -> None:
        """
        Assign or unassign a clicked die, otherwise drop it on a slot or return it to the tray.

        Args:
            index (int): The index of the dropped die.
            position (tuple[int, int]): The position of the mouse.
        """
        self.dice[index].release()
        if clicked and self.view_model.slot_of(index) is not None:
            self.view_model.unassign(index)
        elif clicked:
            slot = self.view_model.first_empty_slot(index)
            if slot is not None:
                self.view_model.assign(index, slot)
        else:
            slot = next(
                (
                    slot
                    for slot, rect in self.slot_rects.items()
                    if rect.collidepoint(position)
                ),
                None,
            )
            if slot is None:
                self.view_model.unassign(index)
            else:
                self.view_model.assign(index, slot)

        die_index: int
        die: Die
        for die_index, die in enumerate(self.dice):
            assigned: DiceSlot | None = self.view_model.slot_of(die_index)
            if assigned is None:
                die.rect.center = self.homes[die_index]
            else:
                die.rect.center = self.slot_rects[assigned].center
