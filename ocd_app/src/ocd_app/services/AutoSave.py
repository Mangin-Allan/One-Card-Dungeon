"""Keep the crash copy of a game up to date at each turn, so a crash doesn't lose the game."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ocd_app.shared.IGameManagerService import IGameManagerService
    from ocd_app.shared.ISaveService import ISaveService


class AutoSave:
    """
    The autosave of a game: its crash copy (crash_<players>_<id>.json in the API).

    At the start of each turn, the game is written in its crash copy, in the background so the
    game doesn't wait for the API. The copy is left when the game crashes (or the partner does),
    and is listed with the other saves:
    - "Save and exit": the game is saved in its save, and the crash copy is deleted;
    - "Exit" without saving, or the end of the game: the crash copy is deleted, the save is kept;
    - a crash: the crash copy stays, beside the save, one turn further at most.

    A game loaded from a crash copy writes its turns in that copy, which replaces its save
    once the game is saved.

    Attributes:
        game_manager (IGameManagerService): The game; its save_id and crash_id are kept on it.
        save_service (ISaveService): Where the saves are kept.

    Methods:
        start_thread(job) -> None:
            Run a job in a new thread (how the copy is written by default).
        new_turn(self) -> None:
            Write the game in its crash copy, if a new turn started.
        save(self) -> bool:
            Save the game in its save, and delete its crash copy.
        discard(self) -> None:
            Stop the autosave and delete the crash copy (the game is left or over).
        stop(self) -> None:
            Stop the autosave and keep the crash copy (the game was cut).
    """

    def __init__(
        self,
        game_manager: IGameManagerService,
        save_service: ISaveService,
        run_in_background: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        """
        Start the autosave of a game.

        Args:
            game_manager (IGameManagerService): The game.
            save_service (ISaveService): Where the saves are kept.
            run_in_background (Callable | None): Runs the writes of the copy (start_thread if not given).
        """
        self.game_manager = game_manager
        self.save_service = save_service
        self._run = AutoSave.start_thread if run_in_background is None else run_in_background
        # One write at a time: a save or a deletion waits for the copy being written.
        self._lock = threading.Lock()
        self._last_turn: str | None = None
        self._stopped = False

    @staticmethod
    def start_thread(job: Callable[[], None]) -> None:
        """
        Run a job in a new thread, which doesn't keep the application open.

        Args:
            job (Callable[[], None]): The job.
        """
        threading.Thread(target=job, daemon=True).start()

    def new_turn(self) -> None:
        """Write the game in its crash copy if a new turn started since the last copy."""
        data = self.game_manager.turn_save()
        if self._stopped or data is None or data == self._last_turn:
            return
        self._last_turn = data
        self._run(lambda: self._write(data))

    def _write(self, data: str) -> None:
        with self._lock:
            if self._stopped:
                return
            gm = self.game_manager
            crash_id = self.save_service.save_crash(gm.crash_id, gm.save_id, gm.game_id(), data)
            if crash_id is not None:
                gm.crash_id = crash_id

    def save(self) -> bool:
        """
        Save the game in its save (created the first time), then delete its crash copy.

        Returns:
            bool: True if saved; False if the game server didn't give the game in time
                (multiplayer) or the API refused it, the crash copy is then kept.
        """
        with self._lock:
            gm = self.game_manager
            try:
                data = gm.serialise()
            except TimeoutError:
                return False
            save_id = self.save_service.save(gm.save_id, gm.game_id(), data)
            if save_id is None:
                return False
            gm.save_id = save_id
            # The game is left once saved: a copy still waiting must not come back.
            self._stopped = True
            self._delete_copy()
            return True

    def discard(self) -> None:
        """Stop the autosave and delete the crash copy: the game is left without saving, or over."""
        with self._lock:
            self._stopped = True
            self._delete_copy()

    def stop(self) -> None:
        """Stop the autosave and keep the crash copy: the game was cut (crash, partner gone)."""
        self._stopped = True

    def _delete_copy(self) -> None:
        gm = self.game_manager
        if gm.crash_id is not None:
            self.save_service.delete(gm.crash_id)
            gm.crash_id = None
