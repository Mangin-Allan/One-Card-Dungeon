"""State of the Load Game screen: the saves, their opening and their deletion, independent from pygame."""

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
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Observable import Observable, Readable, computed
from ocd_app.view_models.DeleteSavePopupViewModel import DeleteSavePopupViewModel
from ocd_app.view_models.RemoteGameLauncher import RemoteGameLauncher
from ocd_app.views.GameView import GameView


class LoadGameMessage(Enum):
    """Semantic messages shown by the load-game screen."""

    NONE = "none"
    SAVE_WITH_DIFFERENT_PLAYERS = "save_with_different_players"
    SAVE_UNREADABLE = "save_unreadable"
    SERVER_REFUSED_SAVE = "server_refused_save"
    SERVER_TIMEOUT = "server_timeout"


class LoadGameViewModel:
    """
    State and interactions of the load-game screen, independent from Pygame.

    The requests to the API (the list of the saves, the content of a save, a deletion) run in the
    background (``tasks``): the screen shows their result when they answer. In a party, the lobby
    is followed until the game server opens the loaded game.

    Attributes:
        LAUNCH_TIMEOUT_MS (int): How long the screen waits for the game server to open the game.
        navigation_manager (NavigationManager): Used to open the loaded game, or the main menu.
        save_service (ISaveService): Where the saves of the logged player are kept.
        session (Session): The logged player, and their partner in a party.
        tasks (Tasks): The requests and the lobby followed by the screen (cancelled with the view).
        saves (Observable[tuple[SaveSummary, ...]]): The saves of the player, newest first.
        listed (Observable[bool]): Whether the list of the saves has been read.
        no_save (Readable[bool]): Whether the list is read and empty.
        busy (Observable[bool]): Whether a save is being read or deleted: the screen waits.
        launching (Observable[bool]): Whether the game server is opening the loaded game (party):
            the screen waits, at most ``LAUNCH_TIMEOUT_MS``.
        pending_delete (Observable[SaveSummary | None]): The save waiting for a confirmation of its deletion.
        delete_popup (Readable[DeleteSavePopupViewModel | None]): The popup that confirms that deletion.
        message (Observable[LoadGameMessage]): The message shown to the player, until the next action.

    Methods:
        load_party(self, save: SaveSummary) -> None:
            Open the game of a save: alone on this computer, or with the party through the game server.
        tick(self, dt_ms: int) -> None:
            Give up waiting for the game server after ``LAUNCH_TIMEOUT_MS``.
        ask_delete, cancel_delete, confirm_delete:
            Delete a save in two steps.
        back(self) -> None:
            Go back to the main menu.
    """

    LAUNCH_TIMEOUT_MS: int = 30000

    def __init__(self, navigation_manager: NavigationManager, save_service: ISaveService | None = None) -> None:
        """
        Ask the API for the saves of the player, and follow the lobby.

        Args:
            navigation_manager (NavigationManager): Used to open the loaded game.
            save_service (ISaveService | None): Where the saves are kept (the shared service if not given).
        """
        self.navigation_manager = navigation_manager
        self.save_service = ISaveService.instance() if save_service is None else save_service
        self.session = IAuthService.instance().session
        self.tasks = Tasks()
        self.saves: Observable[tuple[SaveSummary, ...]] = Observable(())
        self.listed = Observable(False)
        self.no_save: Readable[bool] = computed(
            lambda: self.listed.value and not self.saves.value, self.listed, self.saves
        )
        self.busy = Observable(False)
        self.launching = Observable(False)
        self.pending_delete: Observable[SaveSummary | None] = Observable(None)
        self.delete_popup: Readable[DeleteSavePopupViewModel | None] = self.pending_delete.map(self._delete_popup)
        self.message = Observable(LoadGameMessage.NONE)
        self._sent_save: SaveSummary | None = None
        self._launch_elapsed_ms = 0
        self._loaded_save: SaveSummary | None = None
        self.tasks.run(self.save_service.list_saves, self._on_listed)
        service = IPartyService.instance()
        self.tasks.watch(service.party_state, self._on_party, now=False)
        self.tasks.watch(service.game_ready, self._on_game_ready, now=False)
        self.tasks.later(lambda: self._on_game_ready(service.game_ready_event))

    def _on_listed(self, saves: list[SaveSummary]) -> None:
        self.saves.value = tuple(saves)
        self.listed.value = True

    def load_party(self, save: SaveSummary) -> None:
        """
        Read a save in the background, then open its game, or stay on the screen with a message.

        In a party (only the leader comes to this screen), the game is loaded by the game server
        for both players, and opens on both screens once the server is ready.

        Args:
            save (SaveSummary): The save.
        """
        if self.busy.value or self.launching.value:
            return
        self.message.value = LoadGameMessage.NONE
        # The leader was player 1 of the save: each player gets back their own character.
        if self.session.partner is not None and save.players != (self.session.player, self.session.partner):
            self.message.value = LoadGameMessage.SAVE_WITH_DIFFERENT_PLAYERS
            return
        self.busy.value = True
        save_id = save.id
        self.tasks.run(lambda: self.save_service.load(save_id), lambda save_json: self._on_loaded(save, save_json))

    def _on_loaded(self, save: SaveSummary, save_json: str | None) -> None:
        self.busy.value = False
        if self.session.partner is not None:
            self._send_to_party(save, save_json)
        else:
            self._open(save, save_json)

    def _open(self, save: SaveSummary, save_json: str | None) -> None:
        """Open the game of a save on this computer (with its bot partner, if it had one)."""
        if save_json is None:
            self.message.value = LoadGameMessage.SAVE_UNREADABLE
            return
        try:
            opened = LocalCoopGameManagerService if save.with_bot else LibGameManagerService
            game_manager = opened.from_save(save_json, save.name, save.save_id, save.crash_id)
        except (ValueError, TypeError, KeyError, IndexError, ArgumentError):
            self.message.value = LoadGameMessage.SAVE_UNREADABLE
            return
        self.navigation_manager.goto(lambda screen, manager: GameView(screen, manager, game_manager))

    def _send_to_party(self, save: SaveSummary, save_json: str | None) -> None:
        """Send the save to the game server, which loads it for both players."""
        try:
            data: object = json.loads(save_json or "")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            self.message.value = LoadGameMessage.SAVE_UNREADABLE
            return
        service = IPartyService.instance()
        service.set_launch_mode("load", str(save.id), cast(dict[str, Any], data))
        self._sent_save = save
        self._launch_elapsed_ms = 0
        self.launching.value = True
        self._on_party(service.party)

    def _on_party(self, party: dict[str, Any]) -> None:
        """In a party, launch the loaded game once the game server has the save."""
        sent = self._sent_save
        if sent is None or party.get("save_id") != str(sent.id) or not party.get("can_start"):
            return
        self._loaded_save, self._sent_save = sent, None
        # The game is joined when the lobby says it is ready (_on_game_ready).
        self.tasks.run(IPartyService.instance().launch_game, lambda _room: None, self._on_launch_failed)

    def tick(self, dt_ms: int) -> None:
        """
        Called at each frame: give up waiting when the game server does not open the game in time.

        A game the game server opens later is still joined (the guest joins it too).

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        if not self.launching.value:
            return
        self._launch_elapsed_ms += dt_ms
        if self._launch_elapsed_ms >= self.LAUNCH_TIMEOUT_MS:
            self._sent_save = None  # a late answer of the lobby launches nothing
            self.launching.value = False
            self.message.value = LoadGameMessage.SERVER_TIMEOUT

    def _on_launch_failed(self, error: Exception) -> None:
        """The game server refused the game; any other error is a bug, raised again."""
        if not isinstance(error, (httpx.HTTPError, OSError)):
            raise error
        self.launching.value = False
        self.message.value = LoadGameMessage.SERVER_REFUSED_SAVE

    def _on_game_ready(self, ready: dict[str, Any] | None) -> None:
        """In a party, join the game the game server opened (the guest joins it from the main menu)."""
        if not ready or self.session.partner is None:
            return
        IPartyService.instance().game_ready_event = None  # joined: no other screen joins it again
        loaded = self._loaded_save
        opened = RemoteGameLauncher.open_saved_game(
            self.navigation_manager,
            ready,
            None if loaded is None else loaded.save_id,
            None if loaded is None else loaded.crash_id,
        )
        if not opened:
            self.launching.value = False
            self.message.value = LoadGameMessage.SAVE_UNREADABLE

    def ask_delete(self, save: SaveSummary) -> None:
        """
        Ask to delete a save: nothing is deleted until the deletion is confirmed.

        Args:
            save (SaveSummary): The save to delete.
        """
        self.message.value = LoadGameMessage.NONE
        self.pending_delete.value = save

    def _delete_popup(self, save: SaveSummary | None) -> DeleteSavePopupViewModel | None:
        """The popup that confirms the deletion asked (None: nothing is asked)."""
        if save is None:
            return None
        return DeleteSavePopupViewModel(save, on_confirm=self.confirm_delete, on_cancel=self.cancel_delete)

    def cancel_delete(self) -> None:
        """Give up the deletion asked, the save is kept."""
        self.pending_delete.value = None

    def confirm_delete(self) -> None:
        """Delete the save asked in the API, then its row in the list."""
        pending = self.pending_delete.value
        if pending is None or self.busy.value:
            return
        self.pending_delete.value = None
        self.busy.value = True
        self.tasks.run(lambda: self.save_service.delete(pending.id), lambda _deleted: self._on_deleted(pending))

    def _on_deleted(self, deleted: SaveSummary) -> None:
        self.busy.value = False
        # The save may already be gone (deleted from another computer): the row goes anyway.
        self.saves.value = tuple(save for save in self.saves.value if save.id != deleted.id)

    def back(self) -> None:
        """Go back to the main menu."""
        # Imported here: the main menu leads to this screen.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
