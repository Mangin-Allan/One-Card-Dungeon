"""A button of a composed view: the look of the Button component, driven by bindings."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from ocd_app.components.Button import Button
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class ButtonNode(Node):
    """
    A clickable button. Its label and its state can follow values of the view model.

    The hover is given by the root (the node never reads the mouse), and each change of state
    invalidates the button: no view has to know when to redraw it.
    It is drawn by the Button component, so both kinds of views have the same buttons.
    A label wider than the button is cut at its border: the button never draws outside its
    rectangle (a cut label means the text is too long or the button too small).

    Attributes:
        on_click (Callable[[], object]): Called when the enabled button is clicked (its result
            is ignored, so a view model method that tells whether something changed fits).
    """

    interactive = True
    BORDER_WIDTH: int = 2  # the border drawn by the Button component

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
        self.on_click = on_click
        self.icon = icon
        self._look = Button(self.rect, theme, "", lambda: None, primary=primary)
        self.bind_prop(label, self.set_label)
        self.bind_prop(enabled, self.set_enabled)
        self.bind_prop(selected, self.set_selected)

    @property
    def label(self) -> str:
        """The text of the button."""
        return self._look.label

    @property
    def enabled(self) -> bool:
        """Whether the button reacts to clicks."""
        return self._look.enabled

    def set_label(self, label: str) -> None:
        """Show another text."""
        if label != self._look.label:
            self._look.label = label
            self.invalidate()

    @property
    def selected(self) -> bool:
        """Whether the button is highlighted as the current choice."""
        return self._look.selected

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable (grey out) the button."""
        if enabled != self._look.enabled:
            self._look.enabled = enabled
            self.invalidate()

    def set_selected(self, selected: bool) -> None:
        """Highlight the button as the current choice, or not."""
        if selected != self._look.selected:
            self._look.selected = selected
            self.invalidate()

    def on_arranged(self) -> None:
        self._look.rect = Rect(self.rect)

    def on_hover_changed(self) -> None:
        self._look.hovered = self.hovered
        self.invalidate()

    def handle_event(self, event: Event) -> bool:
        """A left click calls on_click if the button is enabled; the click is consumed anyway."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._look.enabled:
                self.on_click()
            return True
        return False

    def draw(self, surface: Surface) -> None:
        previous_clip = surface.get_clip()
        surface.set_clip(self.rect.clip(previous_clip))
        self._look.draw(surface)
        if self.icon is not None:
            surface.blit(self.icon, self.icon.get_rect(center=self.rect.center))
        surface.set_clip(previous_clip)
        # A long label covers the border: the border is drawn again over it.
        pygame.draw.rect(surface, self._look.theme.GRIS_BORD, self.rect, width=self.BORDER_WIDTH)
