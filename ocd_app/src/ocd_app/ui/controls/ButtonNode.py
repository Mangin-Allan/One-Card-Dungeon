"""A clickable button, driven by bindings."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from ocd_app.components.TextLayout import fit_text_font
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop
from pygame.event import Event
from pygame.surface import Surface


class ButtonNode(Node):
    """
    A clickable button. Its label and its state can follow values of the view model.

    The hover is given by the root (the node never reads the mouse), and each change of state
    invalidates the button: no view has to know when to redraw it.
    A label too wide for the button takes a smaller font, then is cut at its border: the button
    never draws outside its rectangle (a cut label means the text is too long or the button too
    small).

    Attributes:
        theme (Theme): The colors and the font of the button.
        primary (bool): Whether it uses the accent color (main action of the screen).
        icon (Surface | None): A picture drawn at the center, over the label.
        on_click (Callable[[], object]): Called when the enabled button is clicked (its result
            is ignored, so a view model method that tells whether something changed fits).
    """

    interactive = True
    BORDER_WIDTH: int = 2

    def __init__(
        self,
        theme: Theme,
        label: Prop[str],
        on_click: Callable[[], object],
        *,
        primary: bool = False,
        enabled: Prop[bool] = True,
        selected: Prop[bool] = False,
        icon: Surface | None = None,
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create a button.

        Args:
            theme (Theme): The colors and the font of the button.
            label (Prop[str]): The text, fixed or followed from the view model.
            on_click (Callable[[], object]): Called when the enabled button is clicked.
            primary (bool): Whether it uses the accent color (main action of the screen).
            enabled (Prop[bool]): Whether it reacts to clicks, fixed or followed from the view model.
            selected (Prop[bool]): Whether it is highlighted as the current choice (a language...).
            icon (Surface | None): A picture drawn at the center, over the label.
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent (the theme's button height by default).
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        super().__init__(
            width=width, height=theme.BUTTON_HEIGHT if height is None else height, visible=visible
        )
        self.theme = theme
        self.on_click = on_click
        self.primary = primary
        self.icon = icon
        self._label = ""
        self._enabled = True
        self._selected = False
        self.bind_prop(label, self.set_label)
        self.bind_prop(enabled, self.set_enabled)
        self.bind_prop(selected, self.set_selected)

    @property
    def label(self) -> str:
        """The text of the button."""
        return self._label

    @property
    def enabled(self) -> bool:
        """Whether the button reacts to clicks."""
        return self._enabled

    def set_label(self, label: str) -> None:
        """Show another text."""
        if label != self._label:
            self._label = label
            self.invalidate()

    @property
    def selected(self) -> bool:
        """Whether the button is highlighted as the current choice."""
        return self._selected

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable (grey out) the button."""
        if enabled != self._enabled:
            self._enabled = enabled
            self.invalidate()

    def set_selected(self, selected: bool) -> None:
        """Highlight the button as the current choice, or not."""
        if selected != self._selected:
            self._selected = selected
            self.invalidate()

    def on_hover_changed(self) -> None:
        self.invalidate()

    def handle_event(self, event: Event) -> bool:
        """A left click calls on_click if the button is enabled; the click is consumed anyway."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._enabled:
                self.on_click()
            return True
        return False

    def draw(self, surface: Surface) -> None:
        """Draw the button: its colors depend on its state (selected, disabled, primary, hovered)."""
        theme = self.theme
        if self._selected or (self._enabled and self.primary):  # a disabled button still shows the current choice
            background, text_color = theme.CUIVRE_CLAIR, theme.CHARBON
        elif not self._enabled:
            background, text_color = theme.FER_NOIR, theme.GRIS_BORD
        elif self.hovered:
            background, text_color = theme.CUIVRE, theme.OS_CLAIR
        else:
            background, text_color = theme.FER_NOIR, theme.OS_CLAIR

        previous_clip = surface.get_clip()
        surface.set_clip(self.rect.clip(previous_clip))
        pygame.draw.rect(surface, background, self.rect)
        font = fit_text_font(
            self._label, theme.get_font, self.rect.width - 2 * theme.GRID, theme.GRID * 2, theme.GRID
        )
        text = font.render(self._label, False, text_color)
        surface.blit(text, text.get_rect(center=self.rect.center))
        if self.icon is not None:
            surface.blit(self.icon, self.icon.get_rect(center=self.rect.center))
        surface.set_clip(previous_clip)
        # Drawn last: a long label does not cover it.
        pygame.draw.rect(surface, theme.GRIS_BORD, self.rect, width=self.BORDER_WIDTH)
