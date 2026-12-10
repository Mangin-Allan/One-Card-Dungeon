"""The entry point of the game: open the window and run the game loop."""

import multiprocessing
from importlib.resources import files
from pathlib import Path

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.AudioManager import AudioManager
from ocd_app.services.Config import Config
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Preferences import PreferencesStore
from ocd_app.services.RedrawDebugger import RedrawDebugger
from ocd_app.services.ResponsiveDisplay import ResponsiveDisplay
from ocd_app.services.Themes import Theme
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.views.LoginView import LoginView


def main(start_view: ViewFactory = LoginView) -> None:
    """
    Open the window and run the game loop until the window is closed.

    Args:
        start_view (ViewFactory): The first view shown (LoginView by default). Another
            view can be given to try it on its own, e.g. the view template.
    """
    pygame.init()
    pygame.display.set_mode(Config.MIN_WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("One Card Dungeon")
    clock = pygame.time.Clock()
    assets_dir = Path(__file__).resolve().parents[2] / "assets"
    if not assets_dir.is_dir():
        assets_dir = Path(str(files("ocd_app") / "assets"))
    preferences = PreferencesStore.instance(Path(Config.PREFERENCES_FILE)).preferences
    AssetManager.instance(str(assets_dir))
    InternationalisationService.getInstance(assets_dir)

    running = True

    # Redraw debugger: F3 toggles it, OCD_DEBUG_REDRAW=1 enables it at launch.
    # Installed before the first view so its initial draw is tracked too.
    redraw_debugger = RedrawDebugger()
    redraw_debugger.install()

    # The views draw on a canvas of the shape of the window, scaled to fill it.
    # Installed after the debugger, so the debugger sees the regions of the window.
    display = ResponsiveDisplay(Config.MIN_WINDOW_SIZE)
    display.install()
    screen = display.canvas
    theme = Theme()  # created after pygame.init(): its fonts need pygame
    AudioManager.instance(Path(Config.SOUNDS_FOLDER), preferences).start_music()
    navigator = NavigationManager(start_view, screen, theme)

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                redraw_debugger.toggle()
            elif event.type == pygame.WINDOWSIZECHANGED:
                if display.resize():  # new shape: the view lays out again on the new canvas
                    navigator.set_screen(display.canvas)
            else:
                event = display.map_event(event)
                redraw_debugger.begin_event(event)
                navigator.current_view.handle_event(event)
                redraw_debugger.end_event()

        # What the other threads left: answers of the API, messages of the lobby.
        MainThreadExecutor.run_pending()

        # The session has ended (refresh token refused or expired): log in again.
        if IAuthService.instance().session.expired and not isinstance(navigator.current_view, LoginView):
            IPartyService.reset()  # out of the lobby: the next login may be another player
            navigator.goto(LoginView)

        dt_ms: int = clock.tick(60)
        redraw_debugger.begin("update")  # the animations of the view
        navigator.current_view.update(dt_ms)
        redraw_debugger.end_event()
        redraw_debugger.tick()

    # The game is closed: end the session in the API (its refresh token can no longer be used).
    IAuthService.instance().logout()


if __name__ == "__main__":
    # Executable (PyInstaller): the processes of the bot must run their task, not a new game.
    multiprocessing.freeze_support()
    main()