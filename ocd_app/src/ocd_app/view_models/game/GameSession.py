"""The saves of the game played on the game screen, leaving it, and following the game server."""

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.AutoSave import AutoSave
from ocd_app.shared.ISaveService import ISaveService
from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.GamePhase import GamePhase


class GameSession:
    """
    The game as a session: its saves, leaving it, and following the states of the game server.

    The player who saves the game keeps its crash copy (autosave), from screen to screen: it is
    made with the first session of the game.

    Methods:
        autosave(self) -> None:
            Write the game in its crash copy if a new turn started.
        save_game(self) -> bool:
            Save the game in the API.
        discard_crash_copy(self) -> None:
            Delete the crash copy, once the game is over.
        leave_if_ended(self) -> bool:
            Go back to the main menu if the other player has left the game.
        leave_cut_game(self) -> None, quit_game(self) -> None:
            Leave the game, keeping its crash copy (game cut) or deleting it (left without saving).
        sync_network_state(self) -> tuple[bool, bool]:
            Follow a state sent by the game server.
    """

    def __init__(
        self,
        context: GameContext,
        phase: GamePhase,
        navigation_manager: NavigationManager | None,
        save_service: ISaveService,
    ) -> None:
        """
        Start the crash copy of the game if it has none yet, and write the current turn in it.

        Args:
            context (GameContext): The game seen by the screen.
            phase (GamePhase): Whether the game can be saved now.
            navigation_manager (NavigationManager | None): Used to leave the game (None in some tests).
            save_service (ISaveService): Where the game is saved.
        """
        self.context = context
        self.phase = phase
        self.navigation_manager = navigation_manager
        game_manager = context.game_manager
        if phase.shows_settings and game_manager.auto_save is None:
            game_manager.auto_save = AutoSave(game_manager, save_service)
        self.autosave()

    def autosave(self) -> None:
        """Write the game in its crash copy if a new turn started (player who saves only)."""
        auto_save = self.context.game_manager.auto_save
        if auto_save is not None:
            auto_save.new_turn()

    def save_game(self) -> bool:
        """
        Save the game in the API, under the identifier of the game, and delete its crash copy.

        The same game always goes to the same save: saving it again replaces its previous save.
        A game loaded from a crash copy goes to the save the copy was made from.

        Returns:
            bool: True if saved, False if the game can't be saved now (the dice are rolled),
                the game server didn't give the game in time (multiplayer), or the API refused it.
        """
        auto_save = self.context.game_manager.auto_save
        if not self.phase.can_save or auto_save is None:
            return False
        return auto_save.save()

    def discard_crash_copy(self) -> None:
        """The game is over: there is nothing left to go on with in its crash copy."""
        auto_save = self.context.game_manager.auto_save
        if auto_save is not None:
            auto_save.discard()

    def leave_if_ended(self) -> bool:
        """
        Go back to the main menu if the other player has left the game (multiplayer).

        Returns:
            bool: True if the game is over and the main menu is opened.
        """
        if not self.context.game_manager.has_ended or self.navigation_manager is None:
            return False
        from ocd_app.views.HomeView import HomeView

        self.leave_cut_game()
        self.navigation_manager.goto(HomeView)
        return True

    def leave_cut_game(self) -> None:
        """Leave a game cut by the other player or the network: its crash copy is kept, to go on later."""
        game_manager = self.context.game_manager
        if game_manager.auto_save is not None:
            game_manager.auto_save.stop()
        game_manager.leave()

    def quit_game(self) -> None:
        """Leave the game without saving: its crash copy is deleted, its save is kept."""
        self.discard_crash_copy()
        self.context.game_manager.leave()

    def sync_network_state(self) -> tuple[bool, bool]:
        """
        Synchronize state from network server in multiplayer if dirty.

        Returns:
            tuple[bool, bool]: (state_changed, level_changed)
        """
        if not self.context.game_manager.consume_dirty():
            return False, False
        self.autosave()
        return True, self.context.follow_level()
