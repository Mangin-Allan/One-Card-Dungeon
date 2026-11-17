from importlib.resources import files
from pathlib import Path

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.Config import Config
from ocd_app.services.RedrawDebugger import RedrawDebugger
from ocd_app.services.ScaledDisplay import ScaledDisplay
from ocd_app.services.Themes import Theme
from ocd_app.views.HomeView import HomeView


def main(start_view: ViewFactory = HomeView) -> None:
    """
    Open the window and run the game loop until the window is closed.

    Args:
        start_view (ViewFactory): The first view shown (HomeView by default). Another
            view can be given to try it on its own, e.g. the view template.
    """
    pygame.init()
    pygame.display.set_mode(Config.MIN_WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("One Card Dungeon")
    clock = pygame.time.Clock()
    assets_dir = Path(str(files("ocd_app") / "assets"))
    if not assets_dir.exists():
        assets_dir = Path(__file__).resolve().parents[2] / "assets"
    AssetManager.instance(str(assets_dir))

    running = True

    # Redraw debugger: F3 toggles it, OCD_DEBUG_REDRAW=1 enables it at launch.
    # Installed before the first view so its initial draw is tracked too.
    redraw_debugger = RedrawDebugger()
    redraw_debugger.install()

    # Installed after the debugger: the debugger then sees the regions of the window.
    # The views draw on a canvas of fixed size, scaled to the window (black bars around).
    display = ScaledDisplay(Config.MIN_WINDOW_SIZE)
    display.install()
    screen = display.canvas

    theme = Theme()  # created after pygame.init(): its fonts need pygame
    navigator = NavigationManager(start_view, screen, theme)

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                redraw_debugger.toggle()
            elif event.type == pygame.VIDEORESIZE:
                display.resize(_resized_window(display, (event.w, event.h)))
            else:
                event = display.map_event(event)
                redraw_debugger.begin_event(event)
                navigator.current_view.handle_event(event)
                redraw_debugger.end_event()

        dt_ms: int = clock.tick(60)
        redraw_debugger.begin("update")  # the animations of the view
        navigator.current_view.update(dt_ms)
        redraw_debugger.end_event()
        redraw_debugger.tick()


def _resized_window(display: ScaledDisplay, size: tuple[int, int]) -> pygame.Surface:
    """
    Get the window after a resize, raised to the minimum size when it is too small.

    Args:
        display (ScaledDisplay): The display that knows the minimum size.
        size (tuple[int, int]): The size chosen by the user.

    Returns:
        pygame.Surface: The display surface of the window.
    """
    clamped = display.viewport.clamp_window(size)
    if clamped != size:
        return pygame.display.set_mode(clamped, pygame.RESIZABLE)
    return pygame.display.get_surface()


if __name__ == "__main__":
    main()