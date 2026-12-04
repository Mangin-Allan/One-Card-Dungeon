"""A die that can be dragged with the mouse."""

import pygame
from ocd_app.managers.AssetManager import AssetManager
from pygame.rect import Rect
from pygame.surface import Surface


class Die:
    """
    A die drawn with the dice sprites, that follows the mouse while it is dragged.

    Attributes:
        SIZE (int): The size of the die in pixels (the size of the sprites).
        BLANK (int): The face of a die that has not been rolled yet (no pips).
        value (int): The value of the die, between 1 and 6 (BLANK before the roll).
        face (int): The face drawn: the value, or another one while the die rolls.
        rect (Rect): The position and the size of the die.
        dragging (bool): If the die follows the mouse.

    Methods:
        contains(self, position: tuple[int, int]) -> bool:
            Tell whether a position is inside the die.
        grab(self, position: tuple[int, int]) -> None:
            Start dragging the die from a position.
        drag_to(self, position: tuple[int, int]) -> None:
            Move the dragged die with the mouse.
        release(self) -> None:
            Stop dragging the die.
        draw(self, surface: Surface) -> None:
            Render the die on a surface.
    """

    SIZE: int = 64
    BLANK: int = 0

    def __init__(self, value: int, center: tuple[int, int], size: int = SIZE) -> None:
        """
        Create a die (spawn).

        Args:
            value (int): The value of the die, between 1 and 6, or BLANK before the roll.
            center (tuple[int, int]): Where the die appears.
            size (int): The side of the die, in pixels.
        """
        self.value: int = value
        self.face: int = value
        self.rect: Rect = Rect(0, 0, size, size)
        self.rect.center = center
        self.dragging: bool = False
        self._grab_offset: tuple[int, int] = (0, 0)

    def contains(self, position: tuple[int, int]) -> bool:
        """
        Args:
            position (tuple[int, int]): The (x, y) position, in screen pixels.

        Returns:
            bool: True if the position is inside the die.
        """
        return self.rect.collidepoint(position)

    def grab(self, position: tuple[int, int]) -> None:
        """
        Start dragging the die. The die keeps the same offset to the mouse, so it does not jump.

        Args:
            position (tuple[int, int]): The position of the mouse.
        """
        self.dragging = True
        self._grab_offset = (
            self.rect.centerx - position[0],
            self.rect.centery - position[1],
        )

    def drag_to(self, position: tuple[int, int]) -> None:
        """
        Move the die with the mouse, only while it is dragged.

        Args:
            position (tuple[int, int]): The position of the mouse.
        """
        if self.dragging:
            self.rect.center = (
                position[0] + self._grab_offset[0],
                position[1] + self._grab_offset[1],
            )

    def release(self) -> None:
        """Stop dragging the die."""
        self.dragging = False

    def draw(self, surface: Surface) -> None:
        """
        Render the die: the black dice sprite, then the pips of its face (none for BLANK).

        Args:
            surface (Surface): The surface on which the die is drawn.
        """
        assets: AssetManager = AssetManager.instance()
        background: Surface | None = assets.get("dice_black")
        if background is None:
            pygame.draw.rect(surface, (255, 0, 255), self.rect, 2)
            return
        surface.blit(background, self.rect)
        if self.face == self.BLANK:
            return
        pips: Surface | None = assets.get(f"pips_{self.face}")
        if pips is None:
            pygame.draw.rect(surface, (255, 0, 255), self.rect, 2)
            return
        surface.blit(pips, self.rect)
