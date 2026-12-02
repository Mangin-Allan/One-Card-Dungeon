"""The dice: rolled with a button, animated, then dragged by the player into the slots."""

from collections.abc import Callable
from enum import Enum

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.Die import Die
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.DiceSlot import DiceSlot
from pygame.rect import Rect
from pygame.surface import Surface


class TrayPhase(Enum):
    """What the tray is doing."""

    WAITING = "waiting"  # blank dice, the Roll dice button is shown
    ROLLING = "rolling"  # the faces scroll, nothing reacts to the mouse
    PLACING = "placing"  # the dice are assigned to the slots, then validated


class DiceTray:
    """
    The 3 dice in a row, the move / attack / defense slots under them, and a button at the bottom.

    1. WAITING: the dice are blank, the "Roll dice" button calls on_roll, which rolls the dice
       at once (RollDiceAction) and returns their values.
    2. ROLLING: the faces scroll (update(dt_ms), once per frame), then the dice stop on the rolled values.
    3. PLACING: clicking a die assigns it to the first empty slot; clicking it again returns it
       home. Dragging still allows dropping it on a chosen slot. The "Validate" button, in place
       of "Roll dice", is only enabled when every slot has a die.

    Attributes:
        SLOT_PADDING (int): The space around a die inside its slot.
        phase (TrayPhase): What the tray is doing.
        view_model (DiceAssignmentViewModel): Which die is in which slot.
        animation (DiceRollAnimation | None): The rolling animation, None before the roll.
        homes (list[tuple[int, int]]): The spawn position (center) of each die.
        slot_rects (dict[DiceSlot, Rect]): The position and the size of each slot.
        dice (list[Die]): The dice, in the order of player.dices.
        theme (Theme): The colors to draw with.
        roll_button (Button): Rolls the dice, shown while WAITING.
        validate_button (Button): Sends the (move, attack, defense) indices to on_validate,
            shown from the roll, at the same place as roll_button.

    Methods:
        handle_event(self, event: pygame.event.Event) -> list[Rect]:
            Roll, click or drag the dice, validate, get the areas to redraw.
        update(self, dt_ms: int) -> list[Rect]:
            Move the rolling animation forward, get the areas to redraw.
        draw_background(self, surface: Surface) -> None:
            Render the slots, drawn once in the background.
        draw(self, surface: Surface) -> None:
            Render the button of the phase, then the dice.
    """

    SLOT_PADDING: int = 2 * Theme.GRID

    def __init__(
        self,
        area: Rect,
        theme: Theme,
        on_roll: Callable[[], tuple[int, int, int]],
        on_validate: Callable[[tuple[int, int, int]], None],
    ) -> None:
        """
        Spawn blank dice at the top of the area, the slots in the middle, the Roll dice button at the bottom.

        Args:
            area (Rect): The part of the screen given to the tray.
            theme (Theme): The colors to draw with.
            on_roll (Callable[[], tuple[int, int, int]]): Called when Roll dice is clicked: rolls the
                dice (RollDiceAction) and returns their values (player.dices).
            on_validate (Callable[[tuple[int, int, int]], None]): Called with the (move, attack, defense)
                die indices when the player validates, ready for AssignDiceAction.
        """
        self.theme: Theme = theme
        self.i18n = InternationalisationService.getInstance()
        self.phase: TrayPhase = TrayPhase.WAITING
        self.view_model: DiceAssignmentViewModel = DiceAssignmentViewModel((Die.BLANK, Die.BLANK, Die.BLANK))
        self.animation: DiceRollAnimation | None = None
        self._on_roll: Callable[[], tuple[int, int, int]] = on_roll
        columns: list[int] = [area.left + area.width * (column + 1) // 4 for column in range(3)]
        self.homes: list[tuple[int, int]] = [(x, area.top + area.height // 6) for x in columns]
        self.slot_rects: dict[DiceSlot, Rect] = {}
        x: int
        slot: DiceSlot
        for x, slot in zip(columns, (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE), strict=True):
            rect: Rect = Rect(0, 0, Die.SIZE + self.SLOT_PADDING, Die.SIZE + self.SLOT_PADDING)
            rect.center = (x, area.top + area.height // 2)
            self.slot_rects[slot] = rect
        self.dice: list[Die] = [Die(Die.BLANK, home) for home in self.homes]
        self._dragged: int | None = None
        self._drag_start_pos: tuple[int, int] = (0, 0)
        self._drag_moved: bool = False

        button_rect: Rect = Rect(0, 0, area.width // 2, theme.BUTTON_HEIGHT)
        button_rect.midbottom = area.midbottom
        self.roll_button: Button = Button(
            button_rect, theme, self.i18n.getValue("game_roll_dice"), self._roll, primary=True
        )
        self.validate_button: Button = Button(
            button_rect.copy(),
            theme,
            self.i18n.getValue("game_validate_dice"),
            lambda: on_validate(self.view_model.to_indices()),
            primary=True,
        )
        self.validate_button.enabled = False

    @property
    def button(self) -> Button:
        """
        Returns:
            Button: The button of the current phase (Roll dice while WAITING, Validate after).
        """
        return self.roll_button if self.phase is TrayPhase.WAITING else self.validate_button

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
        if self.phase is TrayPhase.ROLLING:
            return []
        before: list[Rect] = [die.rect.copy() for die in self.dice]
        was_phase: TrayPhase = self.phase
        was_enabled: bool = self.validate_button.enabled
        self._apply(event)

        dirty: list[Rect] = [
            old.union(die.rect) for old, die in zip(before, self.dice, strict=True) if old != die.rect
        ]
        if self.phase is not was_phase:
            dirty.extend(die.rect.copy() for die in self.dice)
        if self.phase is not was_phase or self.validate_button.enabled != was_enabled:
            dirty.append(self.validate_button.rect.copy())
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
            self.phase = TrayPhase.PLACING
        return [self.dice[index].rect.copy() for index in changed]

    def draw_background(self, surface: Surface) -> None:
        """
        Render the part of the tray that never changes: the slots and their icon.
        It is drawn once, in the background of the view.

        Args:
            surface (Surface): The surface on which the slots are drawn.
        """
        assets: AssetManager = AssetManager.instance()
        slot: DiceSlot
        rect: Rect
        for slot, rect in self.slot_rects.items():
            pygame.draw.rect(surface, self.theme.FER_NOIR, rect)
            pygame.draw.rect(surface, self.theme.GRIS_BORD, rect, 2)
            icon: Surface | None = assets.get(slot.value)
            if icon is not None:
                surface.blit(icon, icon.get_rect(midtop=(rect.centerx, rect.bottom + self.theme.GRID)))

    def draw(self, surface: Surface) -> None:
        """
        Render the part of the tray that changes: the button of the phase, then the dice.
        The dragged die is drawn last, above the others.

        Args:
            surface (Surface): The surface on which the tray is drawn.
        """
        self.button.draw(surface)
        die: Die
        for die in sorted(self.dice, key=lambda die: die.dragging):
            die.draw(surface)

    def _roll(self) -> None:
        """Roll the dice now (on_roll), then let the animation show the results."""
        values: tuple[int, int, int] = self._on_roll()
        self.view_model = DiceAssignmentViewModel(values)
        self.animation = DiceRollAnimation(values)
        index: int
        die: Die
        for index, die in enumerate(self.dice):
            die.value = values[index]
            die.face = self.animation.faces[index]
        self.phase = TrayPhase.ROLLING

    def _apply(self, event: pygame.event.Event) -> None:
        """
        Update the dice and the buttons for an event.

        Args:
            event (pygame.event.Event): The event to handle.
        """
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.phase is TrayPhase.WAITING:
                self.roll_button.click(event.pos)
                return
            if self.validate_button.click(event.pos):
                return
            index: int
            die: Die
            for index, die in enumerate(self.dice):
                if die.contains(event.pos):
                    die.grab(event.pos)
                    self._dragged = index
                    self._drag_start_pos = event.pos
                    self._drag_moved = False
                    return
        elif event.type == pygame.MOUSEMOTION and self._dragged is not None:
            if event.pos != self._drag_start_pos:
                self._drag_moved = True
            self.dice[self._dragged].drag_to(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._dragged is not None:
            clicked = not self._drag_moved and event.pos == self._drag_start_pos
            self._drop(self._dragged, event.pos, clicked)
            self._dragged = None
            self._drag_moved = False

    def _drop(self, index: int, position: tuple[int, int], clicked: bool = False) -> None:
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
                (slot for slot, rect in self.slot_rects.items() if rect.collidepoint(position)), None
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
        self.validate_button.enabled = self.view_model.is_complete
