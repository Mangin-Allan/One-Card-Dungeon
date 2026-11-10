from typing import ClassVar

import pygame
from ocd_app.services.Theme import Color, Theme


class ButtonSurface:
    """
    A copper / wood plate button of the graphic charter.

    Attributes:
        STYLES (dict): The (background, border, text) colors of each variant and state.
        theme (Theme): The colors and the fonts to draw with.
        label (str): The text of the button.
        rect (pygame.Rect): The position and the size of the button.
        variant (str): The family of the button, "primary" or "secondary".
        hovered (bool): If the mouse is over the button.
        pressed (bool): If the button is being pressed.

    Methods:
        state(self) -> str:
            The current state of the button: "rest", "hover" or "pressed".
        draw(self, target: pygame.Surface) -> None:
            Draw the button on a surface.
        handle_event(self, event: pygame.event.Event) -> bool:
            Update the button with a pygame event and tell if it has been clicked.
    """

    # (background, border, text) of each variant and state
    STYLES: ClassVar[dict[str, dict[str, tuple[Color, Color, Color]]]] = {
        "primary": {
            "rest": (Theme.CUIVRE, Theme.CUIVRE_CLAIR, (0xF4, 0xE5, 0xCB)),
            "hover": ((0x8A, 0x57, 0x36), Theme.CUIVRE_CLAIR, (0xF4, 0xE5, 0xCB)),
            "pressed": ((0x4E, 0x30, 0x23), Theme.CUIVRE_CLAIR, (0xF4, 0xE5, 0xCB)),
        },
        "secondary": {
            "rest": (Theme.BOIS_SOMBRE, Theme.BOIS_BORD, (0xE7, 0xD9, 0xC5)),
            "hover": ((0x38, 0x2C, 0x23), Theme.BOIS_BORD, (0xE7, 0xD9, 0xC5)),
            "pressed": ((0x19, 0x1B, 0x1B), Theme.BOIS_BORD, (0xE7, 0xD9, 0xC5)),
        },
    }

    def __init__(self, theme: Theme, label: str, rect: pygame.Rect, variant: str = "primary") -> None:
        """
        Create a button.

        Args:
            theme (Theme): The colors and the fonts to draw with.
            label (str): The text of the button.
            rect (pygame.Rect): The position and the size of the button.
            variant (str): The family of the button, "primary" or "secondary".

        Raises:
            ValueError: If the variant is unknown.
        """
        if variant not in self.STYLES:
            raise ValueError(f"unknown variant: {variant}")
        self.theme: Theme = theme
        self.label: str = label
        self.rect: pygame.Rect = rect
        self.variant: str = variant
        self.hovered: bool = False
        self.pressed: bool = False

    @property
    def state(self) -> str:
        """
        The current state of the button.

        Returns:
            str: "pressed", "hover" or "rest".
        """
        if self.pressed:
            return "pressed"
        if self.hovered:
            return "hover"
        return "rest"

    def draw(self, target: pygame.Surface) -> None:
        """
        Draw the button on a surface.

        Args:
            target (pygame.Surface): The surface to draw on.
        """
        background: Color
        border: Color
        text: Color
        background, border, text = self.STYLES[self.variant][self.state]
        pygame.draw.rect(target, (0, 0, 0), self.rect.move(0, 4))  # hard shadow, no blur
        pygame.draw.rect(target, background, self.rect)
        pygame.draw.rect(target, border, self.rect, 2)
        rivet_x: int
        for rivet_x in (self.rect.left + 6, self.rect.right - 10):  # rivets
            pygame.draw.rect(target, border, (rivet_x, self.rect.top + 6, 4, 4))
        label: pygame.Surface = self.theme.get_font(18).render(self.label, False, text)
        target.blit(label, label.get_rect(center=self.rect.center))

    def handle_event(self, event: pygame.event.Event) -> bool:
        """
        Update the button with a pygame event.
        A click is a press and a release both done on the button.

        Args:
            event (pygame.event.Event): The event to handle.

        Returns:
            bool: True if the button has just been clicked.
        """
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.pressed = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            was_pressed: bool = self.pressed
            self.pressed = False
            return was_pressed and self.rect.collidepoint(event.pos)
        return False
