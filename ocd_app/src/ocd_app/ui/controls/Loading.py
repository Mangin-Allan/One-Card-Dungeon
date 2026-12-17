"""A veil shown while a request runs in the background: it blocks the screen under it."""

from __future__ import annotations

from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Modal import Modal
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Veil import Veil
from ocd_app.ui.Node import Node, Prop
from ocd_app.ui.Observable import Observable


class Loading(Modal):
    """
    A dark veil over the screen, with a message and animated dots in a box at its center.

    A ``Modal`` whose content is made of nodes (a ``Veil``, a ``Panel`` and a ``Label``): while it
    is shown, it takes every event, nothing can be clicked nor typed under it. Put it last in the
    tree, so it is drawn over everything and receives the keys first.

    Attributes:
        BOX_SIZE (tuple[int, int]): The size of the box of the message.
        DOT_MS (int): How long each step of the dots lasts.
        VEIL_ALPHA (int): How dark the veil is (0 to 255).
        label (Label): The message with its dots: only it is redrawn when the dots move.
    """

    BOX_SIZE: tuple[int, int] = (320, 76)
    DOT_MS: int = 300
    VEIL_ALPHA: int = 180

    def __init__(self, theme: Theme, message: Prop[str], *, visible: Prop[bool]) -> None:
        """
        Create the veil.

        Args:
            theme (Theme): The graphic charter.
            message (Prop[str]): What is waited for, fixed or followed from the view model.
            visible (Prop[bool]): Whether a request runs, followed from the view model.
        """
        self._message = ""
        self._elapsed_ms = 0
        self._text = Observable("")
        self.label = Label(theme, self._text, size=2 * theme.GRID, color=theme.OS_CLAIR)
        width, height = self.BOX_SIZE
        box = Panel(theme, fill=theme.FER_NOIR, border=theme.CUIVRE_CLAIR, width=width, height=height,
                    children=[self.label])
        super().__init__(Node(children=[Veil(theme, alpha=self.VEIL_ALPHA), Align(box)]), visible=visible)
        self.animated = True
        self.bind_prop(message, self.set_message)

    @property
    def text(self) -> str:
        """The text shown, with its dots."""
        return self._text.value

    def set_message(self, message: str) -> None:
        """Show another message."""
        self._message = message
        self._show()

    def _dots(self) -> int:
        return (self._elapsed_ms // self.DOT_MS) % 4

    def _show(self) -> None:
        self._text.value = self._message + "." * self._dots()

    def update(self, dt_ms: int) -> None:
        """Move the dots forward: the label redraws itself when they change."""
        dots = self._dots()
        self._elapsed_ms += dt_ms
        if self._dots() != dots:
            self._show()
