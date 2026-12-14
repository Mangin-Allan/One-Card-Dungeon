"""The popups of the game screen: the pause menu, the rewards of the level, the end of the game."""

from collections.abc import Callable

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Observable import Observable
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel
from ocd_app.view_models.game.GameContext import GameContext
from ocd_app.view_models.game.GameInfo import GameInfo
from ocd_app.view_models.game.GamePhase import GamePhase
from ocd_app.view_models.game.GameSession import GameSession
from ocd_app.view_models.game.GameTurn import GameTurn
from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel


class GamePopups:
    """
    The popups of the screen. Each has its own view model, published in ``pause_menu``,
    ``end_level`` and ``end_game``: the screen shows it over the game, which stays behind.

    Attributes:
        pause_menu (Observable[PauseMenuViewModel | None]): The open pause menu.
        end_level (Observable[EndLvlViewModel | None]): The open rewards popup of the end of the level.
        end_game (Observable[EndGameViewModel | None]): The open popup of the end of the game.

    Methods:
        ending (property) -> bool:
            Whether the popup of the end of the level or of the game is open: nothing is played.
        open_victory, open_game_over (self) -> None:
            Open the popup of the end of the game, won or lost.
        open_end_level(self) -> None:
            Open the rewards popup of the end of the level.
        open_end_if_over(self) -> bool:
            Open the popup of the end of the level or of the game, if it came.
        open_pause_menu(self) -> None:
            Open the pause menu, between two turns only.
    """

    def __init__(
        self,
        context: GameContext,
        info: GameInfo,
        phase: GamePhase,
        session: GameSession,
        turn: GameTurn,
        navigation_manager: NavigationManager | None,
        tasks: Tasks,
        on_reward_chosen: Callable[[], None],
    ) -> None:
        """
        Args:
            context (GameContext): The game seen by the screen.
            info (GameInfo): The hp and the stats of the player, shown by the rewards popup.
            phase (GamePhase): Whether the game or the level is over, and whether it can be saved.
            session (GameSession): The saves of the game, for the pause menu and the end of the game.
            turn (GameTurn): The rewards of the end of the level.
            navigation_manager (NavigationManager | None): Used to leave the game (None in some tests).
            tasks (Tasks): The tasks of the screen: the end of the game waits in a group of them.
            on_reward_chosen (Callable[[], None]): Called once the reward is chosen and its popup closed.
        """
        self.context = context
        self.info = info
        self.phase = phase
        self.session = session
        self.turn = turn
        self.navigation_manager = navigation_manager
        self.tasks = tasks
        self._on_reward_chosen = on_reward_chosen
        self.pause_menu: Observable[PauseMenuViewModel | None] = Observable(None)
        self.end_level: Observable[EndLvlViewModel | None] = Observable(None)
        self.end_game: Observable[EndGameViewModel | None] = Observable(None)

    @property
    def ending(self) -> bool:
        """Whether the popup of the end of the level or of the game is open: nothing is played."""
        return self.end_level.value is not None or self.end_game.value is not None

    def open_victory(self) -> None:
        """Open the victory popup over the screen."""
        self._open_end_game(won=True)

    def open_game_over(self) -> None:
        """Open the game over popup over the screen."""
        self._open_end_game(won=False)

    def _open_end_game(self, won: bool) -> None:
        """The popup of the end of the game: it follows the game server in a group of the screen."""
        self.session.discard_crash_copy()
        self.end_game.value = EndGameViewModel(
            won, self.context.level, self.navigation_manager, self.context.game_manager, tasks=self.tasks.child()
        )

    def open_end_level(self) -> None:
        """Open the end of level rewards popup over the screen: it closes once the reward is chosen."""
        current_hp, max_hp = self.info.player_hp
        self.end_level.value = EndLvlViewModel(
            current_hp=current_hp,
            max_hp=max_hp,
            base_stats=self.info.player_base_stats,
            on_heal=self.turn.heal_player,
            on_upgrade_stat=self.turn.upgrade_player_stat,
            bot_driver=self.context.game_manager.bot_driver,
            on_chosen=self._close_end_level,
        )

    def _close_end_level(self) -> None:
        self.end_level.value = None
        self._on_reward_chosen()

    def open_end_if_over(self) -> bool:
        """
        Once the game or the level is over, open its popup over the screen, in place of the pause menu.

        Returns:
            bool: True if a popup was opened.
        """
        phase = self.phase
        if self.ending or not (phase.is_won or phase.should_open_end_level or phase.is_game_over):
            return False
        self.pause_menu.value = None  # a popup at a time
        if phase.is_won:
            self.open_victory()
        elif phase.should_open_end_level:
            self.open_end_level()
        else:
            self.open_game_over()
        return True

    def open_pause_menu(self) -> None:
        """Open the pause menu over the screen, between two turns only: Resume closes it."""
        if self.navigation_manager is None or self.ending or not self.phase.can_save:
            return
        game_manager = self.context.game_manager
        self.pause_menu.value = PauseMenuViewModel(
            self.navigation_manager,
            on_save=self.session.save_game,
            on_resume=self._close_pause_menu,
            on_exit=self.session.quit_game,
            has_ended=lambda: game_manager.has_ended,
            on_ended=self.session.leave_cut_game,
        )

    def _close_pause_menu(self) -> None:
        self.pause_menu.value = None
