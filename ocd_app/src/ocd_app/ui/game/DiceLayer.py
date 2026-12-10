"""The dice of the game screen, drawn over the panels: in the tray, in the slots, or under the mouse."""

from __future__ import annotations

import pygame
from ocd_app.ui.game.DiceTray import DiceTray
from ocd_app.ui.game.GamePictures import die_picture
from ocd_app.ui.game.PlayerPanel import PlayerPanel
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable
from ocd_app.view_models.DiceTrayViewModel import DICE_COUNT, DiceTrayViewModel
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class DieNode(Node):
    """
    A die of the layer: it shows a face, at the place the layer gives it. The layer receives its
    mouse events; it only reacts to the mouse while the dice can be placed.

    Attributes:
        layer (DiceLayer): The layer that moves it.
        index (int): The index of the die.
        face (int): The face shown (0: no pips).
    """

    def __init__(self, layer: DiceLayer, index: int, pictures: dict[int, Surface]) -> None:
        """
        Create a die.

        Args:
            layer (DiceLayer): The layer that moves it.
            index (int): The index of the die.
            pictures (dict[int, Surface]): The picture of each face.
        """
        super().__init__()
        self.layer = layer
        self.index = index
        self.face = 0
        self.interactive = False
        self._pictures = pictures

    def set_face(self, face: int) -> None:
        """Show another face (while it rolls, then its value)."""
        if face != self.face:
            self.face = face
            self.invalidate()

    def place(self, rect: Rect) -> None:
        """Move the die: its old and its new place are redrawn."""
        if rect != self.rect:
            self.invalidate()
            self.arrange(rect)
            self.invalidate()

    def handle_event(self, event: Event) -> bool:
        return self.layer.handle_die_event(self, event)

    def draw(self, surface: Surface) -> None:
        surface.blit(self._pictures[self.face], self.rect)


class DiceLayer(Node):
    """
    The three dice, over the panels of the right column: in the tray, or in their slot on the cards
    of the player while they are assigned (see DiceTrayViewModel).

    While the dice can be placed, a die clicked goes to the first free slot (or back to the tray),
    and a die dragged follows the mouse, over everything, until it is dropped on a slot (or
    elsewhere: back to the tray).

    Attributes:
        view_model (DiceTrayViewModel): The faces and the slots of the dice.
        tray (DiceTray): The tray, which gives the place of each die out of the slots.
        panel (PlayerPanel): The panel of the player, which gives the slots.
        dice (list[DieNode]): The dice, in the order of the dice of the player.

    Methods:
        place_dice(self) -> None:
            Put each die at its place (the dragged one stays under the mouse).
        handle_die_event(self, die: DieNode, event: Event) -> bool:
            Click or drag a die.
    """

    def __init__(
        self,
        dice: DiceTrayViewModel,
        tray: DiceTray,
        panel: PlayerPanel,
        *,
        enabled: Readable[bool],
        visible: Readable[bool],
    ) -> None:
        """
        Create the dice. The tray and the panel must be placed before the layer.

        Args:
            dice (DiceTrayViewModel): The faces and the slots of the dice.
            tray (DiceTray): The tray of the dice.
            panel (PlayerPanel): The panel of the player.
            enabled (Readable[bool]): Whether the dice can be placed now.
            visible (Readable[bool]): Whether the dice are shown (with the tray).
        """
        self.view_model = dice
        self.tray = tray
        self.panel = panel
        self._enabled = False
        self._dragged: DieNode | None = None
        self._press: tuple[int, int] = (0, 0)
        self._moved = False
        pictures = {value: die_picture(value, tray.die_size) for value in range(7)}
        self.dice = [DieNode(self, index, pictures) for index in range(DICE_COUNT)]
        super().__init__(children=self.dice, visible=visible)
        self.bind(dice.faces, self._show_faces)
        self.bind(dice.slots, lambda _slots: self.place_dice())
        self.bind(enabled, self.set_enabled)

    def _show_faces(self, faces: tuple[int, ...]) -> None:
        for die, face in zip(self.dice, faces, strict=False):
            die.set_face(face)

    def layout_children(self) -> None:
        self.place_dice()  # the tray and the panel are placed before

    def place_dice(self) -> None:
        """Put each die in its slot, or in the tray. The dragged die stays under the mouse."""
        for die, slot in zip(self.dice, self.view_model.slots.value, strict=False):
            if die is not self._dragged:
                die.place(self.tray.home(die.index) if slot is None else self.panel.slot_rect(slot))

    def set_enabled(self, enabled: bool) -> None:
        """Let the dice be placed, or not (they roll, or they are given to the stats)."""
        self._enabled = enabled
        for die in self.dice:
            die.interactive = enabled
        root = self.root
        if root is not None:
            root.request_hover_refresh()
            if not enabled and self._dragged is not None:
                root.capture(None)
                self._dragged = None
                self.place_dice()

    def handle_die_event(self, die: DieNode, event: Event) -> bool:
        """
        A left press grabs the die (centered under the mouse), the mouse moves it, the release drops
        it: in the slot under the mouse, or back to the tray. Released where it was pressed, without
        moving, it is a click: the die goes to the first free slot, or back to the tray.

        Args:
            die (DieNode): The die under the mouse (or the dragged die).
            event (Event): The mouse event.

        Returns:
            bool: True if the event is consumed.
        """
        root = self.root
        if root is None:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._enabled and self._dragged is None:
                self._dragged, self._press, self._moved = die, event.pos, False
                die.place(die.rect.move_to(center=event.pos))
                root.capture(die)
            return True
        if die is not self._dragged:
            return False
        if event.type == pygame.MOUSEMOTION:
            self._moved = self._moved or event.pos != self._press
            die.place(die.rect.move_to(center=event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            root.capture(None)
            self._dragged = None
            if not self._moved and event.pos == self._press:
                self.view_model.click(die.index)
            else:
                self.view_model.drop(die.index, self.panel.slot_at(event.pos))
            self.place_dice()  # back to its place if nothing changed
        return True
