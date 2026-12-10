"""State of the popup that confirms the deletion of a save, independent from pygame."""

from __future__ import annotations

from collections.abc import Callable

from ocd_app.services.SaveSummary import SaveSummary


class DeleteSavePopupViewModel:
    """
    The save the player asked to delete, waiting for a confirmation: nothing is deleted before it.

    The Load Game screen deletes the save (``on_confirm``) or keeps it (``on_cancel``), then
    closes the popup.

    Attributes:
        save (SaveSummary): The save to delete.
        on_confirm (Callable[[], object]): Deletes the save.
        on_cancel (Callable[[], object]): Keeps the save.

    Methods:
        confirm(self) -> None:
            Delete the save.
        cancel(self) -> None:
            Keep the save.
    """

    def __init__(
        self,
        save: SaveSummary,
        on_confirm: Callable[[], object],
        on_cancel: Callable[[], object],
    ) -> None:
        """
        Create the state of the popup.

        Args:
            save (SaveSummary): The save to delete.
            on_confirm (Callable[[], object]): Deletes the save.
            on_cancel (Callable[[], object]): Keeps the save.
        """
        self.save = save
        self.on_confirm = on_confirm
        self.on_cancel = on_cancel

    def confirm(self) -> None:
        """Delete the save."""
        self.on_confirm()

    def cancel(self) -> None:
        """Keep the save."""
        self.on_cancel()
