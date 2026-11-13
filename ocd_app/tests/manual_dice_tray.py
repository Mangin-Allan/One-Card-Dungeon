"""Temporary manual test of the dice drag and drop, until the game view exists."""

from pathlib import Path
from random import randint

import pygame
from ocd_app.components.DiceTray import DiceTray
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.Themes import Theme

ASSETS_DIRECTORY: Path = Path(__file__).parents[1] / "assets"


def main() -> None:
    """Drag the dice into the slots, Validate prints the indices for AssignDiceAction, R rolls again."""
    pygame.init()
    screen: pygame.Surface = pygame.display.set_mode((640, 480))
    AssetManager.instance(ASSETS_DIRECTORY)
    theme: Theme = Theme()
    clock: pygame.time.Clock = pygame.time.Clock()

    def validate(indices: tuple[int, int, int]) -> None:
        print("dices", tray.view_model.dices, "-> (move, attack, defense)", indices)

    def roll() -> DiceTray:
        dices: tuple[int, int, int] = (randint(1, 6), randint(1, 6), randint(1, 6))
        return DiceTray(dices, screen.get_rect().inflate(-80, -80), theme, validate)

    tray: DiceTray = roll()
    # The background is rendered once: in the game view, the board will be drawn in it too.
    background: pygame.Surface = pygame.Surface(screen.get_size())

    def draw_all() -> None:
        background.fill(theme.CHARBON)
        tray.draw_background(background)
        screen.blit(background, (0, 0))
        tray.draw(screen)
        pygame.display.flip()

    draw_all()
    running: bool = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                tray = roll()
                draw_all()
            else:
                dirty: list[pygame.Rect] = tray.handle_event(event)
                if not dirty:
                    continue
                rect: pygame.Rect
                for rect in dirty:
                    screen.set_clip(rect)  # tray.draw only paints inside this area
                    screen.blit(background, rect, rect)  # erase what was there
                    tray.draw(screen)
                screen.set_clip(None)    
                pygame.display.update(dirty)
        clock.tick(60)
    pygame.quit()


if __name__ == "__main__":
    main()
