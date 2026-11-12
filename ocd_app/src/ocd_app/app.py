import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Theme
from ocd_app.views.NewGameView import NewGameView


def main():
    pygame.init()
    screen = pygame.display.set_mode((640, 480))
    pygame.display.set_caption("One Card Dungeon")
    clock = pygame.time.Clock()

    running = True

    theme = Theme()  # created after pygame.init(): its fonts need pygame
    navigator = NavigationManager(NewGameView, screen, theme)

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                navigator.handle_event(event)

        clock.tick(60)


if __name__ == "__main__":
    main()