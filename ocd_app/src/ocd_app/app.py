from importlib.resources import files
from pathlib import Path

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.Config import Config
from ocd_app.services.RedrawDebugger import RedrawDebugger
from ocd_app.services.Themes import Theme
from ocd_app.views.HomeView import HomeView

from ocd_app.managers.NavigationManager import NavigationManager
from pygame._sdl2.video import Window

def main(start_view: ViewFactory = HomeView) -> None:
    """
    Open the window and run the game loop until the window is closed.

    Args:
        start_view (ViewFactory): The first view shown (HomeView by default). Another
            view can be given to try it on its own, e.g. the view template.
    """
    pygame.init()
    screen = pygame.display.set_mode(Config.MIN_WINDOW_SIZE, pygame.RESIZABLE)
    pygame.display.set_caption("One Card Dungeon")
    clock = pygame.time.Clock()
    assets_dir = Path(str(files("ocd_app") / "assets"))
    if not assets_dir.exists():
        assets_dir = Path(__file__).resolve().parents[2] / "assets"
    AssetManager.instance(str(assets_dir))

    
    RATIO = 16 / 9

    fenetre = Window.from_display_module()

    running = True

    # Redraw debugger: F3 toggles it, OCD_DEBUG_REDRAW=1 enables it at launch.
    # Installed before the first view so its initial draw is tracked too.
    redraw_debugger = RedrawDebugger()
    redraw_debugger.install()

    theme = Theme()  # created after pygame.init(): its fonts need pygame
    navigator = NavigationManager(start_view, screen, theme)

    last_video_resize: int | None = None
    last_video_size = Config.MIN_WINDOW_SIZE
    computed_video_size = Config.MIN_WINDOW_SIZE
    computed_axis: None | int = 0
    nouvelle_l = Config.MIN_WINDOW_SIZE[0]
    nouvelle_h = Config.MIN_WINDOW_SIZE[1]
    

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                redraw_debugger.toggle()
            elif event.type == pygame.VIDEORESIZE:
                print("-------------------")
                
                screen = pygame.display.get_surface()
                nouvelle_l, nouvelle_h = event.w, event.h

                print(f"request : ({nouvelle_l},{nouvelle_h})")

                # Ignore l'événement s'il a été déclenché par notre propre correction
                if (computed_axis == 0 and nouvelle_l == computed_video_size[0]) or \
                    (computed_axis == 1 and nouvelle_h == computed_video_size[1]):
                    last_video_resize = None
                    computed_axis = None
                    print("c'est nous")
                    continue

                # Ignore si la dernière mis à jours de l'utilisateur est trop récente
                if last_video_resize == None or last_video_resize + 1000 <= pygame.time.get_ticks():
                    last_video_resize = pygame.time.get_ticks()
                    navigator.set_screen(screen)
                    continue


                
            else:
                redraw_debugger.begin_event(event)
                navigator.current_view.handle_event(event)
                redraw_debugger.end_event()

        if last_video_resize != None and pygame.time.get_ticks() - last_video_resize >= 1000:
            # Détermine si l'utilisateur a surtout modifié la largeur ou la hauteur
            diff_l = abs(nouvelle_l - last_video_size[0])
            diff_h = abs(nouvelle_h - last_video_size[1])

            if diff_l >= diff_h:
                nouvelle_h = int(nouvelle_l / RATIO)
                computed_axis = 1
                print("computing h")
            else:
                nouvelle_l = int(nouvelle_h * RATIO)
                computed_axis = 0
                print("computing l")

            # Taille minimale de sécurité (facultatif)
            # nouvelle_l = max(320, nouvelle_l)
            # nouvelle_h = int(nouvelle_l / RATIO)

            last_video_size = (nouvelle_l, nouvelle_h)
            computed_video_size = last_video_size
            fenetre.size = last_video_size

            print(f"computed : {computed_video_size}")

            last_video_resize = None
            navigator.set_screen(screen)

        dt_ms: int = clock.tick(60)
        redraw_debugger.begin("update")  # the animations of the view
        navigator.current_view.update(dt_ms)
        redraw_debugger.end_event()
        redraw_debugger.tick()


if __name__ == "__main__":
    main()