"""State and actions of the game screen, independent from pygame."""

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.AudioManager import AudioManager
from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_app.shared.ISaveService import ISaveService
from ocd_app.shared.Tasks import Tasks
from ocd_app.view_models.game.GameBot import GameBot
from ocd_app.view_models.game.GameCommands import GameCommands
from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.GameInfo import GameInfo
from ocd_app.view_models.game.GamePhase import GamePhase
from ocd_app.view_models.game.GamePopups import GamePopups
from ocd_app.view_models.game.GameScreen import GameScreen
from ocd_app.view_models.game.GameSession import GameSession
from ocd_app.view_models.game.GameTurn import GameTurn
from ocd_app.view_models.PlayerViewModelFactory import PlayerViewModelFactory


class GameViewModel:
    """
    The game seen by the game screen: it builds the parts of the screen (view_models/game), each
    doing one thing, and gives each the parts it needs.

    The screen follows the observables of ``screen``: after each change of the game (a click, a
    step of a bot, a state sent by the game server), ``screen.refresh`` publishes what the screen
    shows, and only the parts that changed are redrawn. The buttons and the map call ``commands``,
    which play the actions of the turn and publish the result. The popups (the pause menu, the
    rewards of the end of the level, the end of the game) are published by ``popups``: the screen
    shows them over the game, which stays behind.

    Attributes:
        context (GameContext): The game seen by the screen: the current level and the player.
        player_view_model (PlayerViewModel): What the character of the player changes (skill, dice assignment).
        info (GameInfo): What the panels and the map read from the game.
        phase (GamePhase): What the player can do now.
        session (GameSession): The saves, leaving the game, following the game server.
        turn (GameTurn): The actions of a turn.
        tasks (Tasks): What the screen waits for (the states of the game server, and the end of the
            game through its child group), cancelled when the screen goes away.
        popups (GamePopups): The pause menu, the rewards of the level, the end of the game.
        screen (GameScreen): What the screen shows.
        commands (GameCommands): The buttons, the map and the states of the game server.
        bot (GameBot): The bots.
    """

    def __init__(
        self,
        game_manager: IGameManagerService,
        audio: AudioManager | None = None,
        navigation_manager: NavigationManager | None = None,
        save_service: ISaveService | None = None,
    ) -> None:
        """
        Build the parts of the screen from the current map of the game.

        Args:
            game_manager (IGameManagerService): The game.
            audio (AudioManager | None): The sounds of the game (the shared manager if not given).
            navigation_manager (NavigationManager | None): Used to leave the game (None in some tests).
            save_service (ISaveService | None): Where the game is saved (the shared service if not given).

        Raises:
            ValueError: If the game has no current map, or the map has no monster or no player.
        """
        game_manager.consume_dirty()  # multiplayer: the states received before the screen (the map is read below)
        self.context = GameContext(game_manager)
        self.player_view_model = PlayerViewModelFactory.create(game_manager, self.context.player_index)
        self.info = GameInfo(self.context)
        self.phase = GamePhase(self.context, self.player_view_model)
        self.session = GameSession(
            self.context,
            self.phase,
            navigation_manager,
            ISaveService.instance() if save_service is None else save_service,
        )
        self.turn = GameTurn(
            self.context,
            self.info,
            self.phase,
            self.session,
            self.player_view_model,
            AudioManager.instance() if audio is None else audio,
        )
        self.tasks = Tasks()
        self.popups = GamePopups(
            self.context,
            self.info,
            self.phase,
            self.session,
            self.turn,
            navigation_manager,
            self.tasks,
            on_reward_chosen=lambda: self.commands.on_reward_chosen(),
        )
        self.screen = GameScreen(self.context, self.info, self.phase, self.turn, self.popups)
        self.commands = GameCommands(
            self.context, self.info, self.phase, self.session, self.turn, self.popups, self.screen
        )
        self.bot = GameBot(self.context, self.turn, self.popups, self.screen, self.commands, navigation_manager)
        # The states of the game server (or the moves of the bot partner) may come from another
        # thread: they are shown at the next frame, on the thread of the game loop.
        game_manager.set_on_state_updated(lambda: self.tasks.later(self.commands.on_network_update))
