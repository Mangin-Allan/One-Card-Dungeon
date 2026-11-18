"""State of the Load Game screen: the saves, their scrolling and their deletion, independent from pygame."""

from __future__ import annotations

from ctypes import ArgumentError
from enum import Enum
from pathlib import Path

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Config import Config
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.views.GameView import GameView

SaveFile = tuple[Path, float]


class LoadGameAction(Enum):
    """Actions requested by the load-game screen."""

    NONE = "none"
    BACK = "back"
    INVALID_SAVE = "invalid_save"


class LoadGameViewModel:
    """
    State and interactions of the load-game screen, independent from Pygame.

    Attributes:
        navigation_manager (NavigationManager): Used to open the loaded game.
        saved_files (list[SaveFile]): The save files with their modification time, newest first.
        visible_rows (int): How many saves fit in the list.
        scroll_offset (int): The index of the first visible save.
        hovered_row (int): The visible row under the mouse, -1 if none.
        pending_delete (Path | None): The save waiting for a confirmation of its deletion.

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
        save_at_row(self, row: int) -> Path | None:
            Get the save of a visible row.
        load_party(self, file: Path) -> LoadGameAction:
            Open the game of a save.
        ask_delete, cancel_delete, confirm_delete:
            Delete a save in two steps.
        back(self) -> LoadGameAction:
            Ask to go back to the main menu.
    """

    def __init__(self, navigation_manager: NavigationManager, visible_rows: int = 1) -> None:
        """
        Read the save folder and start at the top of the list.

        Args:
            navigation_manager (NavigationManager): Used to open the loaded game.
            visible_rows (int): How many saves fit in the list (at least 1).
        """
        self.navigation_manager = navigation_manager
        self.saved_files: list[SaveFile] = self._get_saved_files()
        self.visible_rows = max(1, visible_rows)
        self.scroll_offset = 0
        self.hovered_row = -1
        self.pending_delete: Path | None = None

    def _get_saved_files(self) -> list[SaveFile]:
        """Return JSON saves, newest first, without failing when the folder is absent."""
        save_folder = Path(Config.SAVED_GAME_FOLDER)
        if not save_folder.is_dir():
            return []
        return sorted(
            (
                (path, path.stat().st_mtime)
                for path in save_folder.iterdir()
                if path.is_file() and path.suffix.lower() == ".json"
            ),
            key=lambda save: save[1],
            reverse=True,
        )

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

    def save_at_row(self, row: int) -> Path | None:
        """
        Return the save represented by a visible row, if one exists.

        Args:
            row (int): The visible row.

        Returns:
            Path | None: The save file, or None if the row is empty.
        """
        index = self.scroll_offset + row
        if row < 0 or index >= len(self.saved_files):
            return None
        return self.saved_files[index][0]

    def load_party(self, file: Path) -> LoadGameAction:
        """
        Open the game of a save file, or stay on the screen if the file is not a valid save.

        Args:
            file (Path): The save file.

        Returns:
            LoadGameAction: NONE when the game is opened, INVALID_SAVE otherwise.
        """
        try:
            game_manager = LibGameManagerService.open_save(file)
        except (OSError, ValueError, TypeError, KeyError, ArgumentError):
            return LoadGameAction.INVALID_SAVE
        self.navigation_manager.goto(
            lambda screen, manager: GameView(screen, manager, game_manager)
        )
        return LoadGameAction.NONE

    def ask_delete(self, file: Path) -> None:
        """
        Ask to delete a save: nothing is deleted until the deletion is confirmed.

        Args:
            file (Path): The save to delete.
        """
        self.pending_delete = file

    def cancel_delete(self) -> None:
        """Give up the deletion asked, the save is kept."""
        self.pending_delete = None

    def confirm_delete(self) -> None:
        """Delete the save asked: its file, and its row in the list."""
        file = self.pending_delete
        if file is None:
            return
        self.pending_delete = None

        # The file may already be gone (deleted outside the game): the row goes anyway.
        file.unlink(missing_ok=True)

        remaining: list[SaveFile] = []
        for save in self.saved_files:
            if save[0] != file:
                remaining.append(save)
        self.saved_files = remaining

        self.scroll_offset = min(self.scroll_offset, self.max_scroll)
        self.hovered_row = -1

    def back(self) -> LoadGameAction:
        """Ask the view to return to the main menu."""
        return LoadGameAction.BACK
