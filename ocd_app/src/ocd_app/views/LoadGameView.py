from __future__ import annotations

from datetime import datetime

import pygame
from pygame import Rect, Surface
from pygame.event import Event

from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.LoadGameViewModel import LoadGameAction, LoadGameViewModel
from ocd_app.views.AbcView import AbcView
from ocd_app.views.HomeView import HomeView


class LoadGameView(AbcView):
    """Display saved games using the shared view lifecycle and dirty regions."""

    MARGIN = 32
    HEADER_HEIGHT = 112
    ROW_HEIGHT = 72
    ROW_GAP = 8
    TABLE_WIDTH = 560
    SCROLLBAR_WIDTH = 8
    SCROLLBAR_GAP = 12

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        self.theme: Theme = navigation_manager.theme
        width, height = screen.get_size()
        table_width = min(self.TABLE_WIDTH, width - 2 * self.MARGIN - self.SCROLLBAR_GAP - self.SCROLLBAR_WIDTH)
        table_left = (width - table_width - self.SCROLLBAR_GAP - self.SCROLLBAR_WIDTH) // 2
        self.table_rect = Rect(table_left, self.HEADER_HEIGHT + 16, table_width,
                               height - self.HEADER_HEIGHT - self.MARGIN - 16)
        self.row_rects = [
            Rect(table_left, self.table_rect.top + index * (self.ROW_HEIGHT + self.ROW_GAP),
                 table_width, self.ROW_HEIGHT)
            for index in range(self._row_count(self.table_rect.height))
        ]
        scrollbar_x = self.table_rect.right + self.SCROLLBAR_GAP
        self.scrollbar_track = Rect(scrollbar_x, self.table_rect.top, self.SCROLLBAR_WIDTH,
                                    self.table_rect.height)
        self.scrollbar_dragging = False
        self.view_model = LoadGameViewModel(navigation_manager, len(self.row_rects))
        self.back_button = Button(Rect(self.MARGIN, self.MARGIN, 64, 56), self.theme, "<", self._back)
        self._title = self._render("LOAD GAME", self.theme.GRID * 5, self.theme.OS_CLAIR)
        self._title_rect = self._title.get_rect(center=(width // 2, self.MARGIN + 34))
        self._empty_message = self._render("NO SAVED GAME", self.theme.GRID * 3, self.theme.GRIS_TEXTE)
        super().__init__(screen, navigation_manager)

    def handle_event(self, event: Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            dirty: list[Rect] = []
            if self.back_button.update_hover(event.pos):
                dirty.append(self.back_button.rect)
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
            if self.scrollbar_track.collidepoint(event.pos) and self.view_model.max_scroll:
                self.scrollbar_dragging = True
                self._set_scroll_from_position(event.pos[1])
                self.refresh_rects([self.table_rect, self.scrollbar_track])
                return
            row = self._row_at(event.pos)
            save = self.view_model.save_at_row(row)
            if save is not None:
                self.view_model.load_party(save)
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
            elif event.key in (pygame.K_UP, pygame.K_PAGEUP):
                if self.view_model.move_scroll(-1):
                    self.refresh_rects([self.table_rect, self.scrollbar_track])

    def draw(self) -> None:
        theme = self.theme
        self.screen.fill(theme.CHARBON)
        self._draw_pixel_frame(self.screen.get_rect(), theme.FER_NOIR, theme.GRIS_BORD)
        self.screen.blit(self._title, self._title_rect)
        self.back_button.draw(self.screen)

        old_clip = self.screen.get_clip()
        self.screen.set_clip(self.table_rect)
        self._draw_rows()
        self.screen.set_clip(old_clip)
        if not self.view_model.saved_files:
            self.screen.blit(self._empty_message, self._empty_message.get_rect(center=self.table_rect.center))
        self._draw_scrollbar()

    def _draw_rows(self) -> None:
        for row, rect in enumerate(self.row_rects):
            save_index = self.view_model.scroll_offset + row
            if save_index >= len(self.view_model.saved_files):
                break
            path, timestamp = self.view_model.saved_files[save_index]
            hovered = row == self.view_model.hovered_row
            fill = self.theme.CUIVRE if hovered else self.theme.BOIS_SOMBRE
            border = self.theme.CUIVRE_CLAIR if hovered else self.theme.CUIVRE
            self._draw_pixel_frame(rect, fill, border, decorative_corners=False)
            name = self._truncate(path.stem, self.theme.GRID * 3, rect.width - 190)
            name_surface = self._render(name, self.theme.GRID * 3, self.theme.OS_CLAIR)
            self.screen.blit(name_surface, (rect.left + 18, rect.top + 13))
            save_surface = self._render("SAVE", self.theme.GRID * 2, self.theme.CUIVRE_TEXTE)
            self.screen.blit(save_surface, (rect.left + 18, rect.top + 43))
            date = datetime.fromtimestamp(timestamp).strftime("%d/%m/%y")
            date_surface = self._render(date, self.theme.GRID * 2, self.theme.GRIS_TEXTE)
            self.screen.blit(date_surface, date_surface.get_rect(midright=(rect.right - 18, rect.centery)))

    def _draw_scrollbar(self) -> None:
        if not self.view_model.max_scroll:
            return
        pygame.draw.rect(self.screen, self.theme.GRIS_BORD, self.scrollbar_track)
        thumb = self._scrollbar_thumb()
        pygame.draw.rect(self.screen, self.theme.CUIVRE_CLAIR, thumb)

    def _scrollbar_thumb(self) -> Rect:
        total = len(self.view_model.saved_files)
        visible = self.view_model.visible_rows
        height = max(32, self.scrollbar_track.height * visible // total)
        travel = self.scrollbar_track.height - height
        top = self.scrollbar_track.top + travel * self.view_model.scroll_offset // self.view_model.max_scroll
        return Rect(self.scrollbar_track.left, top, self.scrollbar_track.width, height)

    def _set_scroll_from_position(self, y: int) -> bool:
        thumb = self._scrollbar_thumb()
        travel = self.scrollbar_track.height - thumb.height
        if travel <= 0:
            return False
        target = max(0, min(travel, y - self.scrollbar_track.top - thumb.height // 2))
        return self.view_model.set_scroll_from_ratio(target / travel)

    def _row_at(self, position: tuple[int, int]) -> int:
        return next((index for index, rect in enumerate(self.row_rects) if rect.collidepoint(position)), -1)

    def _row_dirty_area(self, row: int) -> Rect:
        return self.row_rects[row] if 0 <= row < len(self.row_rects) else Rect(0, 0, 0, 0)

    def _back(self) -> None:
        if self.view_model.back() is LoadGameAction.BACK:
            self.navigation_manager.goto(HomeView)

    def _render(self, text: str, size: int, color: Color) -> Surface:
        return self.theme.get_font(size).render(text, True, color)

    def _truncate(self, text: str, size: int, max_width: int) -> str:
        font = self.theme.get_font(size)
        if font.size(text)[0] <= max_width:
            return text
        while text and font.size(f"{text}...")[0] > max_width:
            text = text[:-1]
        return f"{text}..."

    def _row_count(self, height: int) -> int:
        return max(1, (height + self.ROW_GAP) // (self.ROW_HEIGHT + self.ROW_GAP))

    def _draw_pixel_frame(
        self, rect: Rect, fill: Color, border: Color, decorative_corners: bool = True
    ) -> None:
        pygame.draw.rect(self.screen, fill, rect)
        pygame.draw.rect(self.screen, border, rect, 2)
        if not decorative_corners:
            return
        pygame.draw.rect(self.screen, self.theme.GRIS_BORD, rect.inflate(-8, -8), 1)
