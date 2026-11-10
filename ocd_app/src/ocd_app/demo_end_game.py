"""Démo : affiche la popup Victoire / Défaite sur un faux fond de jeu.

Lancement : make demo-end-game          (victoire)
            make demo-end-game WIN=0    (défaite)
"""
import sys

import pygame
from ocd_app.services.Theme import Theme
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.views.EndGameView import EndGameView


def main(won: bool = True) -> None:
    """
    Run the popup until a button is clicked or the window is closed.

    Args:
        won (bool): True to show the victory popup, False for the defeat one.
    """
    size: tuple[int, int] = (1280, 720)
    pygame.init()
    theme: Theme = Theme()
    screen: pygame.Surface = pygame.display.set_mode(size)
    pygame.display.set_caption("One Card Dungeon")
    clock: pygame.time.Clock = pygame.time.Clock()
    running: bool = True

    def stop() -> None:
        """Leave the loop."""
        nonlocal running
        running = False

    view: EndGameView = EndGameView(theme, size, EndGameViewModel(won, 2), stop, stop)
    while running:
        event: pygame.event.Event
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                stop()
            view.handle_event(event)
        screen.fill(theme.CUIVRE)  # faux fond : la vue En jeu viendra plus tard
        view.draw(screen)
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()


if __name__ == "__main__":
    main(won="defeat" not in sys.argv)
