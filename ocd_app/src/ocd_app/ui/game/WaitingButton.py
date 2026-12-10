"""What the player waits for, shown in place of the action button of the game screen."""

from __future__ import annotations

from ocd_app.services.Themes import Theme
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.Node import Prop


class WaitingButton(ButtonNode):
    """
    A button that can't be clicked nor hovered: what the player waits for (the other player, the
    server, the monsters), followed by dots that come and go while it is shown.

    Attributes:
        DOT_MS (int): How long each step of the dots lasts.
    """

    interactive = False
    DOT_MS = 300

    def __init__(
        self,
        theme: Theme,
        text: Prop[str],
        *,
        width: int,
        height: int,
        visible: Prop[bool],
    ) -> None:
        """
        Create the button.

        Args:
            theme (Theme): The look of the buttons.
            text (Prop[str]): What the player waits for, without the dots.
            width (int): The width asked to the parent.
            height (int): The height asked to the parent.
            visible (Prop[bool]): Whether the player waits, followed from the view model.
        """
        self._text = ""
        self._elapsed_ms = 0
        super().__init__(theme, "", lambda: None, width=width, height=height, visible=visible)
        self.animated = True
        self.bind_prop(text, self.set_text)

    def set_text(self, text: str) -> None:
        """Wait for something else: the dots start again."""
        if text != self._text:
            self._text = text
            self._elapsed_ms = 0
            self.set_label(text)

    def _dots(self) -> int:
        return (self._elapsed_ms // self.DOT_MS) % 4

    def update(self, dt_ms: int) -> None:
        """Move the dots forward (only while the button is shown)."""
        dots = self._dots()
        self._elapsed_ms += dt_ms
        if self._dots() != dots:
            self.set_label(self._text + "." * self._dots())
