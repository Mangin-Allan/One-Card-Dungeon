import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.views.HomeView import HomeView
from ocd_app.services.Themes import Theme


WINDOW_ASPECT_RATIO = 9 / 7
MIN_WINDOW_SIZE = (600, 466)


def main():
    pygame.init()
    screen = pygame.display.set_mode((640, 480))
    pygame.display.set_caption("One Card Dungeon")
    clock = pygame.time.Clock()

    running = True

    theme = Theme()  # created after pygame.init(): its fonts need pygame
    navigator = NavigationManager(HomeView, screen, theme)

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                navigator.handle_event(event)

        clock.tick(60)


if __name__ == "__main__":
    main()