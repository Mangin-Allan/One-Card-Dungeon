"""Open the game screen of a multiplayer game, once the game server has created it."""

import json
from typing import Any

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.RemoteGameManagerService import RemoteGameManagerService
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.views.GameView import GameView
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from pygame import Surface


class RemoteGameLauncher:
    """
    Join the game announced by the game server (GAME_READY) and open its screen.

    Used by New Game and by Load Game, for the leader and the guest alike.

    Methods:
        open(cls, navigation_manager, ready_event, initial_board, save_id, crash_id) -> RemoteGameManagerService:
            Connect to the game and open its screen.
        open_saved_game(cls, navigation_manager, ready_event, save_id, crash_id) -> bool:
            Same for a loaded game, whose board comes from the save sent by the game server.
    """

    @classmethod
    def open(
        cls,
        navigation_manager: NavigationManager,
        ready_event: dict[str, Any],
        initial_board: Board,
        save_id: int | None = None,
        crash_id: int | None = None,
    ) -> RemoteGameManagerService:
        """
        Connect to the game announced by the game server and open its screen.

        Args:
            navigation_manager (NavigationManager): Used to open the game screen.
            ready_event (dict[str, Any]): The GAME_READY message: the room and the index of the player.
            initial_board (Board): The board of the game, until the server sends its state.
            save_id (int | None): The save of a loaded game, which is replaced when it is saved again.
            crash_id (int | None): The crash copy the game was loaded from, which its autosave goes on writing.

        Returns:
            RemoteGameManagerService: The game.
        """
        my_index = int(ready_event["player_index"])
        game_manager = RemoteGameManagerService(
            room_id=str(ready_event["room_id"]),
            player_index=my_index,
            initial_board=initial_board,
            # The game server only accepts the logged players.
            token=IAuthService.instance().session.token or "",
        )
        game_manager.save_id = save_id
        game_manager.crash_id = crash_id

        def build_game_view(screen: Surface, manager: NavigationManager) -> GameView:
            game_view = GameView(screen, manager, game_manager)
            game_view.view_model.player_index = my_index
            game_view.view_model.player = game_view.view_model.current_map.players[my_index]
            return game_view

        navigation_manager.goto(build_game_view)
        return game_manager

    @classmethod
    def open_saved_game(
        cls,
        navigation_manager: NavigationManager,
        ready_event: dict[str, Any],
        save_id: int | None = None,
        crash_id: int | None = None,
    ) -> bool:
        """
        Connect to a loaded game and open its screen: its board comes from the save sent with GAME_READY.

        Args:
            navigation_manager (NavigationManager): Used to open the game screen.
            ready_event (dict[str, Any]): The GAME_READY message, with the save of the game.
            save_id (int | None): The save, which is replaced when it is saved again (leader only).
            crash_id (int | None): The crash copy the game was loaded from (leader only).

        Returns:
            bool: True if the game is opened, False if the message has no readable save.
        """
        save_data = ready_event.get("save_data")
        if not isinstance(save_data, dict):
            return False
        board = GameManager.from_save(save_json=json.dumps(save_data)).board
        cls.open(navigation_manager, ready_event, board, save_id, crash_id)
        return True
