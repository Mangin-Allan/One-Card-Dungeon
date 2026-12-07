"""State of the Load Game screen: the saves, their scrolling and their deletion, independent from pygame."""

from __future__ import annotations

import json
from ctypes import ArgumentError
from enum import Enum
from typing import Any, cast

import httpx
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.services.LocalCoopGameManagerService import LocalCoopGameManagerService
from ocd_app.services.SaveSummary import SaveSummary
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.ISaveService import ISaveService
from ocd_app.view_models.RemoteGameLauncher import RemoteGameLauncher
from ocd_app.views.GameView import GameView


class LoadGameAction(Enum):
    """Actions requested by the load-game screen."""

    NONE = "none"
    BACK = "back"
    INVALID_SAVE = "invalid_save"
    REFUSED = "refused"
    WAITING = "waiting"


class LoadGameMessage(Enum):
    """Semantic messages shown by the load-game screen."""

    NONE = "none"
    SAVE_WITH_DIFFERENT_PLAYERS = "save_with_different_players"
    SAVE_UNREADABLE = "save_unreadable"
    LOADING_GAME = "loading_game"
    SERVER_REFUSED_SAVE = "server_refused_save"


class LoadGameViewModel:
    """
    State and interactions of the load-game screen, independent from Pygame.

    Attributes:
        navigation_manager (NavigationManager): Used to open the loaded game.
        save_service (ISaveService): Where the saves of the logged player are kept.
        saved_files (list[SaveSummary]): The saves of the player, newest first.
        visible_rows (int): How many saves fit in the list.
        scroll_offset (int): The index of the first visible save.
        hovered_row (int): The visible row under the mouse, -1 if none.
        pending_delete (SaveSummary | None): The save waiting for a confirmation of its deletion.
        message (LoadGameMessage): The message shown to the player.

    Methods:
        max_scroll (property) -> int:
            The greatest valid scroll offset.
        set_visible_rows(self, visible_rows: int) -> None:
            Change how many saves fit in the list.
        move_scroll(self, amount: int) -> bool:
            Scroll the list.
        set_scroll_from_ratio(self, ratio: float) -> bool:
            Scroll the list from the position of the scrollbar.
        update_hover(self, row: int) -> bool:
            Store the row under the mouse.
        save_at_row(self, row: int) -> SaveSummary | None:
            Get the save of a visible row.
        load_party(self, save: SaveSummary) -> LoadGameAction:
            Open the game of a save: alone on this computer, or with the party through the game server.
        update(self) -> bool:
            In a party, start the loaded game once the game server has the save, and join it.
        ask_delete, cancel_delete, confirm_delete:
            Delete a save in two steps.
        back(self) -> LoadGameAction:
            Ask to go back to the main menu.
    """

    def __init__(
        self, navigation_manager: NavigationManager, visible_rows: int = 1, save_service: ISaveService | None = None
    ) -> None:
        """
        Ask the API for the saves of the player and start at the top of the list.

        Args:
            navigation_manager (NavigationManager): Used to open the loaded game.
            visible_rows (int): How many saves fit in the list (at least 1).
            save_service (ISaveService | None): Where the saves are kept (the shared service if not given).
        """
        self.navigation_manager = navigation_manager
        self.save_service = ISaveService.instance() if save_service is None else save_service
        self.saved_files: list[SaveSummary] = self.save_service.list_saves()
        self.visible_rows = max(1, visible_rows)
        self.scroll_offset = 0
        self.hovered_row = -1
        self.pending_delete: SaveSummary | None = None
        self.session = IAuthService.instance().session
        self._launching: SaveSummary | None = None
        self._loaded_save: SaveSummary | None = None
        self.message = LoadGameMessage.NONE

    @property
    def max_scroll(self) -> int:
        """Return the greatest valid first-save offset."""
        return max(0, len(self.saved_files) - self.visible_rows)

    def set_visible_rows(self, visible_rows: int) -> None:
        """
        Update the viewport capacity and keep the offset valid.

        Args:
            visible_rows (int): How many saves fit in the list (at least 1).
        """
        self.visible_rows = max(1, visible_rows)
        self.scroll_offset = min(self.scroll_offset, self.max_scroll)

    def move_scroll(self, amount: int) -> bool:
        """
        Move the list and report whether its visible state changed.

        Args:
            amount (int): The number of rows to scroll, negative to go up.

        Returns:
            bool: True if the list moved.
        """
        new_offset = max(0, min(self.max_scroll, self.scroll_offset + amount))
        if new_offset == self.scroll_offset:
            return False
        self.scroll_offset = new_offset
        self.hovered_row = -1
        return True

    def set_scroll_from_ratio(self, ratio: float) -> bool:
        """
        Set the list position from a scrollbar ratio in the [0, 1] range.

        Args:
            ratio (float): 0 for the top of the list, 1 for the bottom.

        Returns:
            bool: True if the list moved.
        """
        new_offset = round(self.max_scroll * max(0.0, min(1.0, ratio)))
        if new_offset == self.scroll_offset:
            return False
        self.scroll_offset = new_offset
        self.hovered_row = -1
        return True

    def update_hover(self, row: int) -> bool:
        """
        Store the visible row under the pointer and report whether it changed.

        Args:
            row (int): The visible row under the mouse (out of the list is stored as -1).

        Returns:
            bool: True if the hovered row changed.
        """
        if row < 0 or row >= min(self.visible_rows, len(self.saved_files) - self.scroll_offset):
            row = -1
        if row == self.hovered_row:
            return False
        self.hovered_row = row
        return True

    def save_at_row(self, row: int) -> SaveSummary | None:
        """
        Return the save represented by a visible row, if one exists.

        Args:
            row (int): The visible row.

        Returns:
            SaveSummary | None: The save, or None if the row is empty.
        """
        index = self.scroll_offset + row
        if row < 0 or index >= len(self.saved_files):
            return None
        return self.saved_files[index]

    def load_party(self, save: SaveSummary) -> LoadGameAction:
        """
        Open the game of a save, or stay on the screen if it can't be read.

        In a party (only the leader comes to this screen), the game is loaded by the game server
        for both players, and opens on both screens once the server is ready (update).

        Args:
            save (SaveSummary): The save.

        Returns:
            LoadGameAction: NONE when the game is opened, WAITING when the game server loads it,
                REFUSED when the party can't load it, INVALID_SAVE when it can't be read.
        """
        if self.session.partner is not None:
            return self._load_with_party(save)
        save_json = self.save_service.load(save.id)
        if save_json is None:
            self.message = LoadGameMessage.SAVE_UNREADABLE
            return LoadGameAction.INVALID_SAVE
        try:
            opened = LocalCoopGameManagerService if save.with_bot else LibGameManagerService
            game_manager = opened.from_save(save_json, save.name, save.save_id, save.crash_id)
        except (ValueError, TypeError, KeyError, IndexError, ArgumentError):
            self.message = LoadGameMessage.SAVE_UNREADABLE
            return LoadGameAction.INVALID_SAVE
        self.navigation_manager.goto(
            lambda screen, manager: GameView(screen, manager, game_manager)
        )
        return LoadGameAction.NONE

    def _load_with_party(self, save: SaveSummary) -> LoadGameAction:
        # The leader was player 1 of the save: each player gets back their own character.
        if save.players != (self.session.player, self.session.partner):
            self.message = LoadGameMessage.SAVE_WITH_DIFFERENT_PLAYERS
            return LoadGameAction.REFUSED
        save_json = self.save_service.load(save.id)
        try:
            data: object = json.loads(save_json or "")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            self.message = LoadGameMessage.SAVE_UNREADABLE
            return LoadGameAction.INVALID_SAVE
        IPartyService.instance().set_launch_mode("load", str(save.id), cast(dict[str, Any], data))
        self._launching = save
        self.message = LoadGameMessage.LOADING_GAME
        return LoadGameAction.WAITING

    def update(self) -> bool:
        """
        In a party, start the loaded game once the game server has the save, then join it
        (the guest joins it from the main menu).

        Returns:
            bool: True if the screen changed (message or game opened).
        """
        if self.session.partner is None:
            return False
        service = IPartyService.instance()
        party = service.party
        launching = self._launching
        if launching is not None and party.get("save_id") == str(launching.id) and party.get("can_start"):
            self._loaded_save, self._launching = launching, None
            try:
                service.launch_game()
            except (httpx.HTTPError, OSError):
                self.message = LoadGameMessage.SERVER_REFUSED_SAVE
                return True

        ready = service.game_ready_event
        if not ready:
            return False
        service.game_ready_event = None
        loaded = self._loaded_save
        opened = RemoteGameLauncher.open_saved_game(
            self.navigation_manager,
            ready,
            None if loaded is None else loaded.save_id,
            None if loaded is None else loaded.crash_id,
        )
        if not opened:
            self.message = LoadGameMessage.SAVE_UNREADABLE
        return True

    def ask_delete(self, save: SaveSummary) -> None:
        """
        Ask to delete a save: nothing is deleted until the deletion is confirmed.

        Args:
            save (SaveSummary): The save to delete.
        """
        self.pending_delete = save

    def cancel_delete(self) -> None:
        """Give up the deletion asked, the save is kept."""
        self.pending_delete = None

    def confirm_delete(self) -> None:
        """Delete the save asked in the API, and its row in the list."""
        pending = self.pending_delete
        if pending is None:
            return
        self.pending_delete = None

        # The save may already be gone (deleted from another computer): the row goes anyway.
        self.save_service.delete(pending.id)
        self.saved_files = [save for save in self.saved_files if save.id != pending.id]

        self.scroll_offset = min(self.scroll_offset, self.max_scroll)
        self.hovered_row = -1

    def back(self) -> LoadGameAction:
        """Ask the view to return to the main menu."""
        return LoadGameAction.BACK
