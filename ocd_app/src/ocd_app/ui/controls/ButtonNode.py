"""A button of a composed view: the look of the Button component, driven by bindings."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

from ocd_app.components.Button import Button
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop


class ButtonNode(Node):
    """
    A clickable button. Its label and its state can follow values of the view model.

    The hover is given by the root (the node never reads the mouse), and each change of state
    invalidates the button: no view has to know when to redraw it.
    It is drawn by the Button component, so both kinds of views have the same buttons.

    Attributes:
        on_click (Callable[[], None]): Called when the enabled button is clicked.
    """

    interactive = True

    def __init__(
        self,
        theme: Theme,
        label: Prop[str],
        on_click: Callable[[], None],
        *,
        primary: bool = False,
        enabled: Prop[bool] = True,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        """
        Create a button.

        Args:
            theme (Theme): The colors and the font of the button.
            label (Prop[str]): The text, fixed or followed from the view model.
            on_click (Callable[[], None]): Called when the enabled button is clicked.
            primary (bool): Whether it uses the accent color (main action of the screen).
            enabled (Prop[bool]): Whether it reacts to clicks, fixed or followed from the view model.
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent (the theme's button height by default).
        """
        super().__init__(width=width, height=theme.BUTTON_HEIGHT if height is None else height)
        self.on_click = on_click
        self._look = Button(self.rect, theme, "", on_click, primary=primary)
        self.bind_prop(label, self.set_label)
        self.bind_prop(enabled, self.set_enabled)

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

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable (grey out) the button."""
        if enabled != self._look.enabled:
            self._look.enabled = enabled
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
        self._look.draw(surface)
