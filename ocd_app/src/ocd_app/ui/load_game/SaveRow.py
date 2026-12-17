"""A save of the Load Game screen: its name, its kind, its date, and a cross to delete it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame
from ocd_app.components.TextLayout import truncate_text
from ocd_app.services.Themes import Theme
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.Node import Node
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


@dataclass(frozen=True)
class SaveLine:
    """
    What a row shows of a save, already translated.

    Attributes:
        title (str): The name of the save.
        kind (str): Solo, with a bot or with a player, and whether it is a crash copy.
        date (str): When it was saved.
    """

    title: str
    kind: str
    date: str


class _DeleteButton(ButtonNode):
    """The cross of a row: the row stays highlighted while the cross is hovered."""

    def on_hover_changed(self) -> None:
        super().on_hover_changed()
        if self.parent is not None:
            self.parent.invalidate()


class SaveRow(Node):
    """
    A row of the list of the saves: a click opens the save, the cross asks to delete it.

    The view builds a row for each save, with what it shows and the actions on that save.
    The name and the kind are cut with "..." to keep room for the date and the cross.

    Attributes:
        DELETE_SIZE (int): The size of the cross.
        TEXT_ROOM (int): The width kept at the right of the name and the kind (the date, the cross).
        on_open (Callable[[], object]): Called when the row is clicked.
        on_delete (Callable[[], object]): Called when the cross is clicked.
        line (SaveLine): What the row shows.
        delete_button (ButtonNode): The cross.
    """

    interactive = True
    DELETE_SIZE: int = 36
    TEXT_ROOM: int = 300

    def __init__(
        self,
        theme: Theme,
        line: SaveLine,
        on_open: Callable[[], object],
        on_delete: Callable[[], object],
    ) -> None:
        """
        Create the row of a save.

        Args:
            theme (Theme): The graphic charter.
            line (SaveLine): What the row shows of the save.
            on_open (Callable[[], object]): Called when the row is clicked.
            on_delete (Callable[[], object]): Called when the cross is clicked.
        """
        super().__init__()
        self.theme = theme
        self.on_open = on_open
        self.on_delete = on_delete
        self.line = line
        self._name_font = theme.get_font(theme.GRID * 3)
        self._small_font = theme.get_font(theme.GRID * 2)
        self._texts: list[tuple[Surface, Rect]] = []
        self.delete_button = self.add(
            _DeleteButton(theme, "X", on_delete, width=self.DELETE_SIZE, height=self.DELETE_SIZE)
        )

    def on_arranged(self) -> None:
        self._render_texts()  # the texts are cut to the width of the row

    def layout_children(self) -> None:
        rect = Rect(0, 0, self.DELETE_SIZE, self.DELETE_SIZE)
        rect.midright = (self.rect.right - 12, self.rect.centery)
        self.delete_button.arrange(rect)

    def _render_texts(self) -> None:
        line, rect, theme = self.line, self.rect, self.theme
        width = rect.width - self.TEXT_ROOM
        name = self._name_font.render(truncate_text(line.title, self._name_font, width), False, theme.OS_CLAIR)
        kind = self._small_font.render(truncate_text(line.kind, self._small_font, width), False, theme.CUIVRE_TEXTE)
        date = self._small_font.render(line.date, False, theme.GRIS_TEXTE)
        date_right = rect.right - 12 - self.DELETE_SIZE - 12
        self._texts = [
            (name, name.get_rect(topleft=(rect.left + 18, rect.top + 13))),
            (kind, kind.get_rect(topleft=(rect.left + 18, rect.top + 43))),
            (date, date.get_rect(midright=(date_right, rect.centery))),
        ]

    @property
    def highlighted(self) -> bool:
        """Whether the row or its cross is hovered."""
        return self.hovered or self.delete_button.hovered

    def on_hover_changed(self) -> None:
        self.invalidate()

    def handle_event(self, event: Event) -> bool:
        """A left click opens the save (the wheel goes up to the list)."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.on_open()
            return True
        return False

    def draw(self, surface: Surface) -> None:
        theme = self.theme
        pygame.draw.rect(surface, theme.CUIVRE if self.highlighted else theme.BOIS_SOMBRE, self.rect)
        pygame.draw.rect(surface, theme.CUIVRE_CLAIR if self.highlighted else theme.CUIVRE, self.rect, 2)
        previous_clip = surface.get_clip()
        surface.set_clip(self.rect.clip(previous_clip))
        for text, rect in self._texts:
            surface.blit(text, rect)
        surface.set_clip(previous_clip)
