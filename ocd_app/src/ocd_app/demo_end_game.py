"""Demo: show the Victory / Defeat popup on a fake game background.

Run: make demo-end-game          (victory)
     make demo-end-game WIN=0    (defeat)
Clicking a button leaves the popup for the temporary view (the in-game view comes later).
"""
import sys

import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from ocd_app.views.AbcView import AbcView
from ocd_app.views.EndGameView import EndGameView


class VictoryView(EndGameView):
    """The victory popup of the demo, at the third level."""

    def __init__(self, screen: pygame.Surface, navigation_manager: NavigationManager) -> None:
        super().__init__(screen, navigation_manager, won=True, level=2)


class DefeatView(EndGameView):
    """The defeat popup of the demo, at the third level."""

    def __init__(self, screen: pygame.Surface, navigation_manager: NavigationManager) -> None:
        super().__init__(screen, navigation_manager, won=False, level=2)


def main(won: bool = True) -> None:
    """
    Run the popup until the window is closed.

    Args:
        won (bool): True to show the victory popup, False for the defeat one.
    """
    pygame.init()
    theme: Theme = Theme()
    screen: pygame.Surface = pygame.display.set_mode((1280, 720))
    pygame.display.set_caption("One Card Dungeon")
    screen.fill(theme.CUIVRE)  # fake background: the in-game view comes later
    start_view: type[AbcView] = VictoryView if won else DefeatView
    navigator: NavigationManager = NavigationManager(start_view, screen, theme)

    clock: pygame.time.Clock = pygame.time.Clock()
    running: bool = True
    while running:
        event: pygame.event.Event
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                navigator.handle_event(event)
        clock.tick(60)
    pygame.quit()


if __name__ == "__main__":
    main(won="defeat" not in sys.argv)
