import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.views.TemporaryView import TemporaryView


def main():
    pygame.init()
    screen = pygame.display.set_mode((500, 500))
    pygame.display.set_caption("Démo Pygame - Surface personnalisée")
    clock = pygame.time.Clock()

    running = True

    navigator = NavigationManager(TemporaryView,screen)

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                navigator.handle_event(event)

        clock.tick(60)


if __name__ == "__main__":
    main()