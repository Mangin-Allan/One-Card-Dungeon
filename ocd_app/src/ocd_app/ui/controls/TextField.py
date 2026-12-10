"""A field in which the player types a text (a pseudo, a password...)."""

from __future__ import annotations

from collections.abc import Callable

import pygame
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.services.Themes import Color, Theme
from ocd_app.ui.Node import Node, Prop
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

_ENTER_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)


class TextField(Node):
    """
    A one line text field. It shows the text of the view model and tells it what is typed:
    the view model decides what the text becomes (length, allowed characters, hidden password).

    Only the focused field receives the keys: the typed text (TEXTINPUT), Backspace and Enter.
    A click on the field asks to focus it. When the text is longer than the field, its end is
    shown (the cursor stays visible); a long placeholder shows its start.

    Attributes:
        on_focus (Callable[[], object] | None): Called when the field is clicked.
        on_type (Callable[[str], object] | None): Called with the typed text, when focused.
        on_erase (Callable[[], object] | None): Called on Backspace, when focused.
        on_submit (Callable[[], object] | None): Called on Enter, when focused.
    """

    interactive = True

    def __init__(
        self,
        theme: Theme,
        text: Prop[str],
        *,
        focused: Prop[bool] = True,
        placeholder: Prop[str] = "",
        on_focus: Callable[[], object] | None = None,
        on_type: Callable[[str], object] | None = None,
        on_erase: Callable[[], object] | None = None,
        on_submit: Callable[[], object] | None = None,
        size: int | None = None,
        fill: Color | None = None,
        border: Color | None = None,
        focused_border: Color | None = None,
        padding: int | None = None,
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create a text field.

        Args:
            theme (Theme): The graphic charter.
            text (Prop[str]): The text shown, followed from the view model (already hidden for a password).
            focused (Prop[bool]): Whether the field receives the keys (it then shows a cursor).
            placeholder (Prop[str]): Shown in grey while the text is empty.
            on_focus (Callable[[], object] | None): Called when the field is clicked.
            on_type (Callable[[str], object] | None): Called with the typed text.
            on_erase (Callable[[], object] | None): Called on Backspace.
            on_submit (Callable[[], object] | None): Called on Enter.
            size (int | None): The size of the font (GRID * 2 + 4 by default).
            fill (Color | None): The background color (FER_NOIR by default).
            border (Color | None): The border when not focused (GRIS_BORD by default).
            focused_border (Color | None): The border when focused (CUIVRE_CLAIR by default).
            padding (int | None): The space between the border and the text (GRID * 2 by default).
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        super().__init__(width=width, height=height, visible=visible)
        self.theme = theme
        self.on_focus = on_focus
        self.on_type = on_type
        self.on_erase = on_erase
        self.on_submit = on_submit
        self._font = theme.get_font(theme.GRID * 2 + 4 if size is None else size)
        self._fill = theme.FER_NOIR if fill is None else fill
        self._border = theme.GRIS_BORD if border is None else border
        self._focused_border = theme.CUIVRE_CLAIR if focused_border is None else focused_border
        self._padding = theme.GRID * 2 if padding is None else padding
        self._text = ""
        self._placeholder = ""
        self._focused = False
        self._surface: Surface | None = None
        self.bind_prop(text, self.set_text)
        self.bind_prop(placeholder, self.set_placeholder)
        self.bind_prop(focused, self.set_focused)

    @property
    def text(self) -> str:
        """The text shown."""
        return self._text

    @property
    def focused(self) -> bool:
        """Whether the field receives the keys."""
        return self._focused

    def set_text(self, text: str) -> None:
        """Show another text."""
        if text != self._text:
            self._text = text
            self._render()

    def set_placeholder(self, placeholder: str) -> None:
        """Show another text while the field is empty."""
        if placeholder != self._placeholder:
            self._placeholder = placeholder
            self._render()

    def set_focused(self, focused: bool) -> None:
        """Give or take the keys (the border and the cursor change)."""
        if focused != self._focused:
            self._focused = focused
            self._render()

    def _render(self) -> None:
        if self._text or not self._placeholder:
            shown, color = self._text + ("_" if self._focused else ""), self.theme.OS_CLAIR
        else:
            shown, color = self._placeholder, self.theme.GRIS_TEXTE
        self._surface = self._font.render(shown, False, color) if shown else None
        self.invalidate()

    def handle_event(self, event: Event) -> bool:
        """A click asks for the focus; the focused field takes the text, Backspace and Enter."""
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1 and self.on_focus is not None:
                self.on_focus()
            return True
        if not self._focused:
            return False
        if event.type == pygame.TEXTINPUT and self.on_type is not None:
            self.on_type(event.text)
            return True
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE and self.on_erase is not None:
                self.on_erase()
                return True
            if event.key in _ENTER_KEYS and self.on_submit is not None:
                self.on_submit()
                return True
        return False

    def draw(self, surface: Surface) -> None:
        border = self._focused_border if self._focused else self._border
        PixelFrame(self.rect, self.theme, self._fill, border, decorative_corners=False).draw(surface)
        if self._surface is None:
            return
        clip = Rect(self.rect).inflate(-2 * self._padding, 0)
        left = clip.left
        if self._text:  # the end of a long text stays visible: it is shifted left by what does not fit
            left += min(0, clip.width - self._surface.get_width())
        previous_clip = surface.get_clip()
        surface.set_clip(clip.clip(previous_clip))
        surface.blit(self._surface, (left, self.rect.centery - self._surface.get_height() // 2))
        surface.set_clip(previous_clip)
