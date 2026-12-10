"""A button of the main menu: a copper frame, with swords or blood around it when hovered."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class MenuButton(Node):
    """
    A button of the main menu. When hovered it turns copper, with two swords beside it (the game
    buttons) or red with blood splatters around it (Quit).

    The decorations go beyond the button: ``bounds`` includes them, so they are erased when the
    mouse leaves.

    Attributes:
        SWORD_GAP (int): The space between the button and each sword.
        label (str): The text of the button.
        on_click (Callable[[], object]): Called when the button is clicked.
        danger (bool): Whether it is red and bleeds when hovered (Quit).
        sword (Surface | None): The sword drawn at its right when hovered (mirrored at its left).
    """

    SWORD_GAP: int = 12
    BLOOD_REACH: int = 14  # how far the blood goes above and below the button
    interactive = True

    def __init__(
        self,
        theme: Theme,
        label: str,
        on_click: Callable[[], object],
        *,
        danger: bool = False,
        sword: Surface | None = None,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        """
        Create a menu button.

        Args:
            theme (Theme): The graphic charter.
            label (str): The text of the button.
            on_click (Callable[[], object]): Called when the button is clicked.
            danger (bool): Whether it is red and bleeds when hovered (Quit).
            sword (Surface | None): The sword drawn beside it when hovered (None: no sword).
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
        """
        super().__init__(width=width, height=height)
        self.theme = theme
        self.label = label
        self.on_click = on_click
        self.danger = danger
        self.sword = sword
        self._mirrored_sword = None if sword is None else pygame.transform.flip(sword, True, False)
        self._text = theme.get_font(theme.GRID * 2).render(label, False, theme.OS_CLAIR)

    def bounds(self) -> Rect:
        """The button and the room of its decorations (swords on the sides, blood around)."""
        reach = 10 if self.sword is None else self.sword.get_width() + self.SWORD_GAP
        return self.rect.inflate(2 * reach + 4, 2 * self.BLOOD_REACH)

    def on_hover_changed(self) -> None:
        self.invalidate()

    def handle_event(self, event: Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.on_click()
            return True
        return False

    def draw(self, surface: Surface) -> None:
        theme, hovered = self.theme, self.hovered
        if hovered and self.danger:
            fill, border = theme.ROUGE_HORREUR, theme.ROUGE_HORREUR_CLAIR
        elif hovered:
            fill, border = theme.CUIVRE, theme.CUIVRE_CLAIR
        else:
            fill, border = theme.BOIS_SOMBRE, theme.CUIVRE
        PixelFrame(self.rect, theme, fill, border, decorative_corners=False).draw(surface)
        surface.blit(self._text, self._text.get_rect(center=self.rect.center))
        if not hovered:
            return
        if self.sword is not None and self._mirrored_sword is not None:
            self._draw_swords(surface, self.sword, self._mirrored_sword)
        if self.danger:
            self._draw_blood(surface)

    def _draw_swords(self, surface: Surface, sword: Surface, mirrored: Surface) -> None:
        top = self.rect.centery - sword.get_height() // 2
        surface.blit(mirrored, (self.rect.left - sword.get_width() - self.SWORD_GAP, top))
        surface.blit(sword, (self.rect.right + self.SWORD_GAP, top))

    def _draw_blood(self, surface: Surface) -> None:
        blood, dark_blood = self.theme.ROUGE_HORREUR_CLAIR, self.theme.ROUGE_HORREUR
        left, top, right, bottom = self.rect.left, self.rect.top, self.rect.right, self.rect.bottom
        drops = (
            (left + 18, top - 8, 4),
            (left + 37, top - 4, 2),
            (right - 22, top - 7, 3),
            (right + 8, top + 16, 3),
            (right + 4, bottom - 10, 2),
            (left - 7, bottom - 14, 3),
            (left + 58, bottom + 7, 3),
        )
        for x, y, radius in drops:
            pygame.draw.circle(surface, blood, (x, y), radius)
        pygame.draw.polygon(surface, dark_blood, ((left + 74, top - 2), (left + 81, top - 2), (left + 77, top + 9)))
        pygame.draw.polygon(
            surface, blood, ((right - 55, bottom - 1), (right - 47, bottom - 1), (right - 51, bottom + 13))
        )
