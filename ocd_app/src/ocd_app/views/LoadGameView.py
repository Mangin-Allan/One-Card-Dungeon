"""The Load Game screen: the list of the saves, to resume or delete one."""

from __future__ import annotations

from typing import ClassVar

import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.SaveSummary import SaveSummary
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.Dynamic import Dynamic
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.ListBox import ListBox
from ocd_app.ui.controls.Loading import Loading
from ocd_app.ui.controls.PopupHost import PopupHost
from ocd_app.ui.controls.ScrollBar import ScrollBar
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.controls.Ticker import Ticker
from ocd_app.ui.Insets import Insets
from ocd_app.ui.load_game.SaveRow import SaveLine, SaveRow
from ocd_app.ui.Node import Node
from ocd_app.ui.Row import Row
from ocd_app.view_models.DeleteSavePopupViewModel import DeleteSavePopupViewModel
from ocd_app.view_models.LoadGameViewModel import LoadGameMessage, LoadGameViewModel
from ocd_app.views.ComposedView import ComposedView
from ocd_app.views.load_game.DeleteSavePopupView import DeleteSavePopupView
from pygame.surface import Surface


class LoadGameView(ComposedView):
    """
    The saves of the player: a click on a row opens its game, the cross of a row asks to delete it
    (with a confirmation popup), the wheel, the arrows and the scroll bar move the list.

    Attributes:
        MARGIN, HEADER_HEIGHT, ROWS_PER_PAGE, ROW_HEIGHT, ROW_GAP, TABLE_WIDTH, SCROLLBAR_WIDTH,
        SCROLLBAR_GAP (int): The layout, in pixels.
        theme (Theme): The graphic charter.
        view_model (LoadGameViewModel): The saves, their opening and their deletion.
        back_button (ButtonNode): Back to the main menu.
        save_list (ListBox): The rows of the saves.
    """

    MARGIN = 32
    HEADER_HEIGHT = 112
    ROWS_PER_PAGE = 4
    ROW_HEIGHT = 72  # the greatest height of a row: the rows are smaller if the window is too short
    ROW_GAP = 8
    TABLE_WIDTH = 560
    SCROLLBAR_WIDTH = 8
    SCROLLBAR_GAP = 12
    MESSAGE_KEYS: ClassVar[dict[LoadGameMessage, str]] = {
        LoadGameMessage.SAVE_UNREADABLE: "load_save_unreadable",
        LoadGameMessage.SERVER_REFUSED_SAVE: "load_server_refused_save",
        LoadGameMessage.SERVER_TIMEOUT: "load_server_timeout",
    }

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen: the saves are asked to the API, and shown when it answers.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = LoadGameViewModel(navigation_manager)
        super().__init__(screen, navigation_manager)

    def compose(self) -> Node:
        """The title and the back button, the list of the saves with its scroll bar, then the popups."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        grid = theme.GRID
        self.back_button = ButtonNode(theme, "<", vm.back, width=64, height=56)
        self.save_list = ListBox(
            vm.saves.map(self._rows),
            rows=self.ROWS_PER_PAGE,
            row_height=self.ROW_HEIGHT,
            gap=self.ROW_GAP,
            padding=0,
        )
        table_height = self.ROWS_PER_PAGE * self.ROW_HEIGHT + (self.ROWS_PER_PAGE - 1) * self.ROW_GAP
        return Decor(theme, children=[
            Align(
                Label(theme, text("load_title"), size=5 * grid, color=theme.OS_CLAIR, height=68),
                anchor="top",
                margin=Insets(top=self.MARGIN),
            ),
            Align(self.back_button, anchor="top-left", margin=Insets.all(self.MARGIN)),
            Align(
                Row(
                    width=self.TABLE_WIDTH + self.SCROLLBAR_GAP + self.SCROLLBAR_WIDTH,
                    height=table_height,
                    gap=self.SCROLLBAR_GAP,
                    children=[
                        Node(children=[
                            self.save_list,
                            Label(theme, text("load_no_game"), size=3 * grid, color=theme.GRIS_TEXTE, visible=vm.no_save),
                        ]),
                        ScrollBar(theme, self.save_list, width=self.SCROLLBAR_WIDTH),
                    ],
                ),
                anchor="top",
                margin=Insets(self.MARGIN, self.HEADER_HEIGHT + 16, self.MARGIN, self.MARGIN),
            ),
            Align(
                Label(theme, vm.message.map(self._message_text), size=2 * grid, color=theme.CUIVRE_TEXTE, height=20),
                anchor="bottom",
                margin=Insets(bottom=16),
            ),
            Shortcut(pygame.K_ESCAPE, vm.back),
            Shortcut((pygame.K_DOWN, pygame.K_PAGEDOWN), lambda: self.save_list.scroll_by(1)),
            Shortcut((pygame.K_UP, pygame.K_PAGEUP), lambda: self.save_list.scroll_by(-1)),
            Dynamic(vm.delete_popup, self._delete_popup),
            Loading(theme, text("loading_default"), visible=vm.busy),
            Loading(theme, text("load_loading_game"), visible=vm.launching),
            Ticker(vm.tick),  # the time given to the game server to open the game
        ])

    def _rows(self, saves: tuple[SaveSummary, ...]) -> tuple[Node, ...]:
        """A row for each save; a click on it opens the save, its cross asks to delete it."""
        vm = self.view_model
        return tuple(
            SaveRow(
                self.theme,
                self._line(save),
                lambda save=save: vm.load_party(save),
                lambda save=save: vm.ask_delete(save),
            )
            for save in saves
        )

    def _line(self, save: SaveSummary) -> SaveLine:
        """What a row shows of a save."""
        return SaveLine(save.title, self._save_kind(save), self._save_time(save))

    def _save_kind(self, save: SaveSummary) -> str:
        """Solo, with a bot or with a player, and whether it is a crash copy."""
        text = self.i18n.getValue
        if save.is_multiplayer:
            kind = f"{text('load_with_player')} - {save.players[1]}"
        elif save.with_bot:
            kind = text("load_solo_with_bot")
        else:
            kind = text("load_solo")
        if save.is_crash:
            kind += f" - {text('load_crash')}"
        return kind

    @staticmethod
    def _save_time(save: SaveSummary) -> str:
        """When the save was made, in the local time."""
        return save.saved_at.astimezone().strftime("%d/%m/%y %H:%M")

    def _message_text(self, message: LoadGameMessage) -> str:
        """The text of a message of the view model (nothing for NONE)."""
        if message is LoadGameMessage.SAVE_WITH_DIFFERENT_PLAYERS:
            return self.i18n.getValue("load_save_with_different_players").format(
                partner=self.view_model.session.partner
            )
        key = self.MESSAGE_KEYS.get(message)
        return "" if key is None else self.i18n.getValue(key)

    def _delete_popup(self, popup: DeleteSavePopupViewModel | None) -> Node | None:
        """The confirmation of the deletion of a save, over the darkened screen (Escape cancels)."""
        if popup is None:
            return None
        save = popup.save
        name = f"{save.title} {self._save_kind(save)} - {self._save_time(save)}"
        return PopupHost(DeleteSavePopupView(self.theme, popup, name), veil=True)
