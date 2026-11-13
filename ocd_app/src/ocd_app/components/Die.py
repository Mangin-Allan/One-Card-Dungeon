"""A die that can be dragged with the mouse."""

import pygame
from ocd_app.managers.AssetManager import AssetManager
from pygame import Rect, Surface


class Die:
    """
    A die drawn with the dice sprites, that follows the mouse while it is dragged.

    Attributes:
        SIZE (int): The size of the die in pixels (the size of the sprites).
        value (int): The value of the die, between 1 and 6.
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

    def __init__(self, value: int, center: tuple[int, int]) -> None:
        """
        Create a die (spawn).

        Args:
            value (int): The value of the die, between 1 and 6.
            center (tuple[int, int]): Where the die appears.
        """
        self.value: int = value
        self.rect: Rect = Rect(0, 0, self.SIZE, self.SIZE)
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
        self._grab_offset = (self.rect.centerx - position[0], self.rect.centery - position[1])

    def drag_to(self, position: tuple[int, int]) -> None:
        """
        Move the die with the mouse, only while it is dragged.

        Args:
            position (tuple[int, int]): The position of the mouse.
        """
        if self.dragging:
            self.rect.center = (position[0] + self._grab_offset[0], position[1] + self._grab_offset[1])

    def release(self) -> None:
        """Stop dragging the die."""
        self.dragging = False

    def draw(self, surface: Surface) -> None:
        """
        Render the die: the black dice sprite, then the pips of its value.

        Args:
            surface (Surface): The surface on which the die is drawn.
        """
        assets: AssetManager = AssetManager.instance()
        background: Surface | None = assets.get("dice_black")
        pips: Surface | None = assets.get(f"pips_{self.value}")
        if background is None or pips is None:
            pygame.draw.rect(surface, (255, 0, 255), self.rect, 2)
            return
        surface.blit(background, self.rect)
        surface.blit(pips, self.rect)
