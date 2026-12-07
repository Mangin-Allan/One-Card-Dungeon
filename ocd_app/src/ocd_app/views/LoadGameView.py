"""The Load Game screen: the list of the saves, to resume or delete one."""

from __future__ import annotations

from collections.abc import Callable
from typing import ClassVar

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.SaveSummary import SaveSummary
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.LoadGameViewModel import (
    LoadGameAction,
    LoadGameMessage,
    LoadGameViewModel,
)
from ocd_app.views.AbcView import AbcView
from ocd_app.views.HomeView import HomeView
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class LoadGameView(AbcView):
    """
    Display saved games using the shared view lifecycle and dirty regions.

    A click on a row opens its game, the cross of a row asks to delete it (with a confirmation popup),
    the wheel and the scrollbar move the list.

    Attributes:
        MARGIN, HEADER_HEIGHT, ROWS_PER_PAGE, ROW_HEIGHT, ROW_GAP, TABLE_WIDTH, SCROLLBAR_WIDTH,
        SCROLLBAR_GAP, DELETE_BUTTON_SIZE (int): The layout, in pixels.
        POPUP_SIZE (tuple[int, int]): The size of the delete confirmation popup.
        theme (Theme): The graphic charter.
        view_model (LoadGameViewModel): The saves and the scrolling.
        table_rect (Rect): The region of the list.
        row_rects (list[Rect]): The region of each visible row.
        scrollbar_track (Rect): The region of the scrollbar.
        scrollbar_dragging (bool): Whether the scrollbar is being dragged.
        back_button (Button): Back to the main menu.
        delete_buttons (list[Button]): The cross of each row.

    Methods:
        handle_event(self, event: Event) -> None:
            Handle the rows, the scrolling, the deletion and the back button.
        draw(self) -> None:
            Draw the whole screen.
    """

    MARGIN = 32
    HEADER_HEIGHT = 112
    ROWS_PER_PAGE = 4
    ROW_HEIGHT = 72  # the greatest height of a row: the rows are smaller if the window is too short
    ROW_GAP = 8
    TABLE_WIDTH = 560
    SCROLLBAR_WIDTH = 8
    SCROLLBAR_GAP = 12
    DELETE_BUTTON_SIZE = 36
    POPUP_SIZE = (420, 200)
    MESSAGE_KEYS: ClassVar[dict[LoadGameMessage, str]] = {
        LoadGameMessage.SAVE_UNREADABLE: "load_save_unreadable",
        LoadGameMessage.LOADING_GAME: "load_loading_game",
        LoadGameMessage.SERVER_REFUSED_SAVE: "load_server_refused_save",
    }

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen: compute the layout of the list, read the saves, then draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        width, height = screen.get_size()
        table_width = min(self.TABLE_WIDTH, width - 2 * self.MARGIN - self.SCROLLBAR_GAP - self.SCROLLBAR_WIDTH)
        table_left = (width - table_width - self.SCROLLBAR_GAP - self.SCROLLBAR_WIDTH) // 2
        # Always ROWS_PER_PAGE saves on a page, the next ones are reached with the scrollbar.
        available_height = height - self.HEADER_HEIGHT - self.MARGIN - 16
        gaps_height = (self.ROWS_PER_PAGE - 1) * self.ROW_GAP
        row_height = min(self.ROW_HEIGHT, (available_height - gaps_height) // self.ROWS_PER_PAGE)
        table_height = self.ROWS_PER_PAGE * row_height + gaps_height
        self.table_rect = Rect(table_left, self.HEADER_HEIGHT + 16, table_width, table_height)
        self.row_rects: list[Rect] = []
        for index in range(self.ROWS_PER_PAGE):
            top = self.table_rect.top + index * (row_height + self.ROW_GAP)
            self.row_rects.append(Rect(table_left, top, table_width, row_height))
        scrollbar_x = self.table_rect.right + self.SCROLLBAR_GAP
        self.scrollbar_track = Rect(scrollbar_x, self.table_rect.top, self.SCROLLBAR_WIDTH,
                                    self.table_rect.height)
        self.scrollbar_dragging = False
        self.view_model = LoadGameViewModel(navigation_manager, len(self.row_rects))
        self.back_button = Button(Rect(self.MARGIN, self.MARGIN, 64, 56), self.theme, "<", self._back)
        self.delete_buttons = self._create_delete_buttons()
        self._create_delete_popup(width, height)
        self._title = self._render(self.i18n.getValue("load_title"), self.theme.GRID * 5, self.theme.OS_CLAIR)
        self._title_rect = self._title.get_rect(center=(width // 2, self.MARGIN + 34))
        self._empty_message = self._render(self.i18n.getValue("load_no_game"), self.theme.GRID * 3, self.theme.GRIS_TEXTE)
        super().__init__(screen, navigation_manager)

    def handle_event(self, event: Event) -> None:
        """
        Handle the rows, the scrolling, the deletion and the back button.

        Args:
            event (Event): The Pygame event to process.
        """
        if self.view_model.pending_delete is not None:
            self._handle_delete_popup_event(event)
            return
        if event.type == pygame.MOUSEMOTION:
            dirty: list[Rect] = []
            if self.back_button.update_hover(event.pos):
                dirty.append(self.back_button.rect)
            for button in self._visible_delete_buttons():
                if button.update_hover(event.pos):
                    dirty.append(button.rect)
            if self.scrollbar_dragging:
                if self._set_scroll_from_position(event.pos[1]):
                    dirty.append(self.table_rect)
                    dirty.append(self.scrollbar_track)
            else:
                row = self._row_at(event.pos)
                previous_row = self.view_model.hovered_row
                if self.view_model.update_hover(row):
                    dirty.append(self._row_dirty_area(previous_row))
                    dirty.append(self._row_dirty_area(row))
            self.refresh_rects(dirty)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.back_button.click(event.pos):
                return
            for button in self._visible_delete_buttons():
                if button.click(event.pos):
                    return
            if self.scrollbar_track.collidepoint(event.pos) and self.view_model.max_scroll:
                self.scrollbar_dragging = True
                self._set_scroll_from_position(event.pos[1])
                self.refresh_rects([self.table_rect, self.scrollbar_track])
                return
            row = self._row_at(event.pos)
            save = self.view_model.save_at_row(row)
            if save is not None and self.view_model.load_party(save) is not LoadGameAction.NONE:
                self.refresh()
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.scrollbar_dragging = False
        elif event.type == pygame.MOUSEWHEEL:
            if self.view_model.move_scroll(-event.y):
                self.refresh_rects([self.table_rect, self.scrollbar_track])
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._back()
            elif event.key in (pygame.K_DOWN, pygame.K_PAGEDOWN):
                if self.view_model.move_scroll(1):
                    self.refresh_rects([self.table_rect, self.scrollbar_track])
            elif event.key in (pygame.K_UP, pygame.K_PAGEUP) and self.view_model.move_scroll(-1):
                self.refresh_rects([self.table_rect, self.scrollbar_track])

    def draw(self) -> None:
        """Draw the whole screen from the state: title, rows, scrollbar, and the popup if open."""
        self._draw_decor()
        self.screen.blit(self._title, self._title_rect)
        self.back_button.draw(self.screen)

        old_clip = self.screen.get_clip()
        self.screen.set_clip(self.table_rect)
        self._draw_rows()
        self.screen.set_clip(old_clip)
        if not self.view_model.saved_files:
            self.screen.blit(self._empty_message, self._empty_message.get_rect(center=self.table_rect.center))
        self._draw_scrollbar()
        if self.view_model.message is not LoadGameMessage.NONE:
            if self.view_model.message is LoadGameMessage.SAVE_WITH_DIFFERENT_PLAYERS:
                message_text = self.i18n.getValue("load_save_with_different_players").format(
                    partner=self.view_model.session.partner
                )
            else:
                message_text = self.i18n.getValue(self.MESSAGE_KEYS[self.view_model.message])
            message = self._render(message_text, self.theme.GRID * 2, self.theme.CUIVRE_TEXTE)
            bottom = self.screen.get_height() - 16
            self.screen.blit(message, message.get_rect(midbottom=(self.screen.get_width() // 2, bottom)))
        if self.view_model.pending_delete is not None:
            self._draw_delete_popup()

    def update(self, dt_ms: int) -> None:
        """
        In a party, open the loaded game once the game server is ready.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        if self.view_model.update() and self.navigation_manager.current_view is self:
            self.refresh()

    def _get_save_kind(self, save: SaveSummary) -> str:
        """Generate the save kind string to display from the save data"""

        if save.is_multiplayer:
            save_kind = f"{self.i18n.getValue('load_with_player')} - {save.players[1]}"
        elif save.with_bot:
            save_kind = self.i18n.getValue("load_solo_with_bot")
        else:
            save_kind = self.i18n.getValue("load_solo")
        if save.is_crash:
            save_kind += f" - {self.i18n.getValue('load_crash')}"

        return save_kind

    def _get_save_time(self, save: SaveSummary) -> str:
        """Generate the save time string to display from the save data"""
        return save.saved_at.astimezone().strftime("%d/%m/%y %H:%M")

    def _draw_rows(self) -> None:
        """Draw the visible saves: name, date and cross."""
        for row, rect in enumerate(self.row_rects):
            save_index = self.view_model.scroll_offset + row
            if save_index >= len(self.view_model.saved_files):
                break
            save = self.view_model.saved_files[save_index]
            hovered = row == self.view_model.hovered_row
            fill = self.theme.CUIVRE if hovered else self.theme.BOIS_SOMBRE
            border = self.theme.CUIVRE_CLAIR if hovered else self.theme.CUIVRE
            self._draw_pixel_frame(rect, fill, border, decorative_corners=False)
            name = self._truncate(save.title, self.theme.GRID * 3, rect.width - 300)
            name_surface = self._render(name, self.theme.GRID * 3, self.theme.OS_CLAIR)
            self.screen.blit(name_surface, (rect.left + 18, rect.top + 13))

            save_surface = self._render(self._truncate(self._get_save_kind(save), self.theme.GRID * 2, rect.width - 300), self.theme.GRID * 2, self.theme.CUIVRE_TEXTE)
            self.screen.blit(save_surface, (rect.left + 18, rect.top + 43))
            date_surface = self._render(self._get_save_time(save), self.theme.GRID * 2, self.theme.GRIS_TEXTE)
            delete_button = self.delete_buttons[row]
            date_right = delete_button.rect.left - 12
            self.screen.blit(date_surface, date_surface.get_rect(midright=(date_right, rect.centery)))
            delete_button.draw(self.screen)

    def _draw_scrollbar(self) -> None:
        """Draw the scrollbar, only when the saves do not fit in the list."""
        if not self.view_model.max_scroll:
            return
        pygame.draw.rect(self.screen, self.theme.GRIS_BORD, self.scrollbar_track)
        thumb = self._scrollbar_thumb()
        pygame.draw.rect(self.screen, self.theme.CUIVRE_CLAIR, thumb)

    def _scrollbar_thumb(self) -> Rect:
        """Return the region of the thumb of the scrollbar, from the scroll offset."""
        total = len(self.view_model.saved_files)
        visible = self.view_model.visible_rows
        height = max(32, self.scrollbar_track.height * visible // total)
        travel = self.scrollbar_track.height - height
        top = self.scrollbar_track.top + travel * self.view_model.scroll_offset // self.view_model.max_scroll
        return Rect(self.scrollbar_track.left, top, self.scrollbar_track.width, height)

    def _set_scroll_from_position(self, y: int) -> bool:
        """
        Scroll the list so that the thumb is centered on a height.

        Args:
            y (int): The height of the mouse on the screen.

        Returns:
            bool: True if the list moved.
        """
        thumb = self._scrollbar_thumb()
        travel = self.scrollbar_track.height - thumb.height
        if travel <= 0:
            return False
        target = max(0, min(travel, y - self.scrollbar_track.top - thumb.height // 2))
        return self.view_model.set_scroll_from_ratio(target / travel)

    def _row_at(self, position: tuple[int, int]) -> int:
        """
        Return the visible row under a position, -1 if none.

        Args:
            position (tuple[int, int]): The position on the screen.
        """
        return next((index for index, rect in enumerate(self.row_rects) if rect.collidepoint(position)), -1)

    def _row_dirty_area(self, row: int) -> Rect:
        """
        Return the region of a row, empty if the row does not exist.

        Args:
            row (int): The visible row.
        """
        return self.row_rects[row] if 0 <= row < len(self.row_rects) else Rect(0, 0, 0, 0)

    # --- Deletion of a save ----------------------------------------------------

    def _create_delete_buttons(self) -> list[Button]:
        """A cross at the right of each row, which asks to delete the save of the row."""
        buttons: list[Button] = []
        size = self.DELETE_BUTTON_SIZE
        for row, row_rect in enumerate(self.row_rects):
            rect = Rect(0, 0, size, size)
            rect.midright = (row_rect.right - 12, row_rect.centery)
            buttons.append(Button(rect, self.theme, "X", self._make_delete_callback(row)))
        return buttons

    def _make_delete_callback(self, row: int) -> Callable[[], None]:
        """Build the action of the cross of a row (a function per row, to keep its number)."""
        def ask_delete() -> None:
            """Ask to delete the save of the row, which opens the confirmation popup."""
            save = self.view_model.save_at_row(row)
            if save is not None:
                self.view_model.ask_delete(save)
                self.refresh()
        return ask_delete

    def _visible_delete_buttons(self) -> list[Button]:
        """The crosses of the rows that show a save."""
        visible: list[Button] = []
        for row, button in enumerate(self.delete_buttons):
            if self.view_model.save_at_row(row) is not None:
                visible.append(button)
        return visible

    def _create_delete_popup(self, width: int, height: int) -> None:
        """Place the confirmation popup in the middle of the screen, with its two buttons."""
        self.delete_popup_rect = Rect((0, 0), self.POPUP_SIZE)
        self.delete_popup_rect.center = (width // 2, height // 2)
        button_width = (self.delete_popup_rect.width - 3 * 24) // 2
        button_top = self.delete_popup_rect.bottom - 24 - self.theme.BUTTON_HEIGHT
        self.cancel_delete_button = Button(
            Rect(self.delete_popup_rect.left + 24, button_top, button_width, self.theme.BUTTON_HEIGHT),
            self.theme, self.i18n.getValue("load_cancel"), self._cancel_delete, primary=True,
        )
        self.confirm_delete_button = Button(
            Rect(self.delete_popup_rect.right - 24 - button_width, button_top, button_width, self.theme.BUTTON_HEIGHT),
            self.theme, self.i18n.getValue("load_delete"), self._confirm_delete,
        )
        self._delete_veil = Surface((width, height), pygame.SRCALPHA)
        self._delete_veil.fill((*self.theme.CHARBON, 200))
        self._delete_title = self._render(self.i18n.getValue("load_delete_confirm_title"), self.theme.GRID * 3, self.theme.OS_CLAIR)

    def _handle_delete_popup_event(self, event: Event) -> None:
        """While the popup is open, only its buttons and Escape (cancel) respond."""
        popup_buttons = [self.cancel_delete_button, self.confirm_delete_button]
        if event.type == pygame.MOUSEMOTION:
            dirty: list[Rect] = []
            for button in popup_buttons:
                if button.update_hover(event.pos):
                    dirty.append(button.rect)
            self.refresh_rects(dirty)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in popup_buttons:
                if button.click(event.pos):
                    return
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._cancel_delete()

    def _cancel_delete(self) -> None:
        self.view_model.cancel_delete()
        self.refresh()

    def _confirm_delete(self) -> None:
        self.view_model.confirm_delete()
        self.refresh()

    def _draw_delete_popup(self) -> None:
        """Darken the screen, then draw the popup with the name of the save to delete."""
        pending = self.view_model.pending_delete
        if pending is None:
            return
        popup = self.delete_popup_rect
        self.screen.blit(self._delete_veil, (0, 0))
        pygame.draw.rect(self.screen, (0, 0, 0), popup.move(0, 4))
        pygame.draw.rect(self.screen, self.theme.FER_NOIR, popup)
        pygame.draw.rect(self.screen, self.theme.GRIS_BORD, popup, 2)
        pygame.draw.rect(self.screen, self.theme.ROUILLE, (popup.left + 32, popup.top, popup.width - 64, 2))
        self.screen.blit(self._delete_title, self._delete_title.get_rect(center=(popup.centerx, popup.top + 36)))
        name = self._truncate(f"{pending.title} {self._get_save_kind(pending)} - {self._get_save_time(pending)}", self.theme.GRID * 2, popup.width - 48)
        name_surface = self._render(name, self.theme.GRID * 2, self.theme.CUIVRE_TEXTE)
        self.screen.blit(name_surface, name_surface.get_rect(center=(popup.centerx, popup.top + 72)))
        self.cancel_delete_button.draw(self.screen)
        self.confirm_delete_button.draw(self.screen)

    def _back(self) -> None:
        if self.view_model.back() is LoadGameAction.BACK:
            self.navigation_manager.goto(HomeView)

    def _render(self, text: str, size: int, color: Color) -> Surface:
        return self.theme.get_font(size).render(text, False, color)

    def _truncate(self, text: str, size: int, max_width: int) -> str:
        """
        Shorten a text with "..." so that it fits in a width.

        Args:
            text (str): The text.
            size (int): The size of the font.
            max_width (int): The greatest width, in pixels.

        Returns:
            str: The text, shortened if needed.
        """
        font = self.theme.get_font(size)
        if font.size(text)[0] <= max_width:
            return text
        while text and font.size(f"{text}...")[0] > max_width:
            text = text[:-1]
        return f"{text}..."

    def _draw_pixel_frame(
        self, rect: Rect, fill: Color, border: Color, decorative_corners: bool = True
    ) -> None:
        """
        Draw a frame with a border, and corner details if asked.

        Args:
            rect (Rect): Where the frame is drawn.
            fill (Color): The background color.
            border (Color): The border color.
            decorative_corners (bool): Whether the corner details are drawn.
        """
        pygame.draw.rect(self.screen, fill, rect)
        pygame.draw.rect(self.screen, border, rect, 2)
        if not decorative_corners:
            return
        pygame.draw.rect(self.screen, self.theme.GRIS_BORD, rect.inflate(-8, -8), 1)
