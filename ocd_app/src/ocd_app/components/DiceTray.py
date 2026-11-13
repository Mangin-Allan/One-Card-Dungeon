"""The rolled dice and the slots where the player drags them."""

from collections.abc import Callable

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.Die import Die
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.Themes import Theme
from ocd_app.view_models.DiceAssignmentViewModel import (
    DiceAssignmentViewModel,
    DiceSlot,
)
from pygame import Rect, Surface


class DiceTray:
    """
    The 3 rolled dice, spawned in a row, the move / attack / defense slots under them,
    and a validate button at the bottom.
    A die is dragged with the left button: dropped on a slot it is assigned to it,
    dropped anywhere else it goes back to its home.
    The validate button is only enabled when every slot has a die.

    Attributes:
        SLOT_PADDING (int): The space around a die inside its slot.
        view_model (DiceAssignmentViewModel): Which die is in which slot.
        homes (list[tuple[int, int]]): The spawn position (center) of each die.
        slot_rects (dict[DiceSlot, Rect]): The position and the size of each slot.
        dice (list[Die]): The dice, in the order of player.dices.
        theme (Theme): The colors to draw with.
        validate_button (Button): Sends the (move, attack, defense) indices to on_validate.

    Methods:
        handle_event(self, event: pygame.event.Event) -> list[Rect]:
            Drag and drop the dice with the mouse, click the validate button, get the areas to redraw.
        draw_background(self, surface: Surface) -> None:
            Render the slots, drawn once in the background.
        draw(self, surface: Surface) -> None:
            Render the validate button, then the dice.
    """

    SLOT_PADDING: int = 2 * Theme.GRID

    def __init__(
        self,
        dices: tuple[int, int, int],
        area: Rect,
        theme: Theme,
        on_validate: Callable[[tuple[int, int, int]], None],
    ) -> None:
        """
        Spawn the dice at the top of the area, the slots in the middle, the validate button at the bottom.

        Args:
            dices (tuple[int, int, int]): The values of the rolled dice (player.dices).
            area (Rect): The part of the screen given to the tray.
            theme (Theme): The colors to draw with.
            on_validate (Callable[[tuple[int, int, int]], None]): Called with the (move, attack, defense)
                die indices when the player validates, ready for AssignDiceAction.
        """
        self.theme: Theme = theme
        self.view_model: DiceAssignmentViewModel = DiceAssignmentViewModel(dices)
        columns: list[int] = [area.left + area.width * (column + 1) // 4 for column in range(3)]
        self.homes: list[tuple[int, int]] = [(x, area.top + area.height // 6) for x in columns]
        self.slot_rects: dict[DiceSlot, Rect] = {}
        x: int
        slot: DiceSlot
        for x, slot in zip(columns, DiceSlot, strict=True):
            rect: Rect = Rect(0, 0, Die.SIZE + self.SLOT_PADDING, Die.SIZE + self.SLOT_PADDING)
            rect.center = (x, area.top + area.height // 2)
            self.slot_rects[slot] = rect
        self.dice: list[Die] = [Die(value, home) for value, home in zip(dices, self.homes, strict=True)]
        self._dragged: int | None = None

        button_rect: Rect = Rect(0, 0, area.width // 2, theme.BUTTON_HEIGHT)
        button_rect.midbottom = area.midbottom
        self.validate_button: Button = Button(
            button_rect, theme, "Validate", lambda: on_validate(self.view_model.to_indices()), primary=True
        )
        self.validate_button.enabled = False

    def handle_event(self, event: pygame.event.Event) -> list[Rect]:
        """
        Grab a die or click the validate button on a left click, move the die with the mouse,
        drop it on release.

        Args:
            event (pygame.event.Event): The event to handle.

        Returns:
            list[Rect]: The areas to redraw (old and new position of each moved die,
                the validate button when it is enabled or disabled), empty if nothing changed.
        """
        before: list[Rect] = [die.rect.copy() for die in self.dice]
        was_enabled: bool = self.validate_button.enabled
        self._apply(event)

        dirty: list[Rect] = [
            old.union(die.rect) for old, die in zip(before, self.dice, strict=True) if old != die.rect
        ]
        if self.validate_button.enabled != was_enabled:
            dirty.append(self.validate_button.rect.copy())
        return dirty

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
        Render the part of the tray that changes: the validate button, then the dice.
        The dragged die is drawn last, above the others.

        Args:
            surface (Surface): The surface on which the tray is drawn.
        """
        self.validate_button.draw(surface)
        die: Die
        for die in sorted(self.dice, key=lambda die: die.dragging):
            die.draw(surface)

    def _apply(self, event: pygame.event.Event) -> None:
        """
        Update the dice and the button for an event.

        Args:
            event (pygame.event.Event): The event to handle.
        """
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.validate_button.click(event.pos):
                return
            index: int
            die: Die
            for index, die in enumerate(self.dice):
                if die.contains(event.pos):
                    die.grab(event.pos)
                    self._dragged = index
                    return
        elif event.type == pygame.MOUSEMOTION and self._dragged is not None:
            self.dice[self._dragged].drag_to(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._dragged is not None:
            self._drop(self._dragged, event.pos)
            self._dragged = None

    def _drop(self, index: int, position: tuple[int, int]) -> None:
        """
        Assign the die to the slot under the mouse, or send it back to the tray, then place every die.

        Args:
            index (int): The index of the dropped die.
            position (tuple[int, int]): The position of the mouse.
        """
        self.dice[index].release()
        slot: DiceSlot | None = next(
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
