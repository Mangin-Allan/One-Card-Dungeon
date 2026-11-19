"""Temporary manual test of the dice roll and drag and drop, until the game view exists.

Roll dice rolls the dice and animates them, then drag them into the slots.
Validate prints the indices for AssignDiceAction, R starts a new turn, F3 shows the redraws.
"""

from pathlib import Path
from random import randint

import pygame
from ocd_app.components.DiceTray import DiceTray
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.RedrawDebugger import RedrawDebugger
from ocd_app.services.Themes import Theme

ASSETS_DIRECTORY: Path = Path(__file__).parents[1] / "assets"


def main() -> None:
    """Run the dice tray alone in a window."""
    pygame.init()
    screen: pygame.Surface = pygame.display.set_mode((640, 480))
    AssetManager.instance(ASSETS_DIRECTORY)
    theme: Theme = Theme()
    clock: pygame.time.Clock = pygame.time.Clock()
    redraw_debugger: RedrawDebugger = RedrawDebugger()
    redraw_debugger.install()

    def roll() -> tuple[int, int, int]:
        # In the game: RollDiceAction(player).execute(map), then return map.players[player].dices.
        return (randint(1, 6), randint(1, 6), randint(1, 6))

    def validate(indices: tuple[int | None, int, int]) -> None:
        print("dices", tray.view_model.dices, "-> (move, attack, defense)", indices)

    def new_tray() -> DiceTray:
        return DiceTray(screen.get_rect().inflate(-80, -80), theme, roll, validate)

    tray: DiceTray = new_tray()
    # The background is rendered once: in the game view, the board will be drawn in it too.
    background: pygame.Surface = pygame.Surface(screen.get_size())

    def render() -> None:
        background.fill(theme.CHARBON)
        tray.draw_background(background)
        screen.blit(background, (0, 0))
        tray.draw(screen)

    def push(dirty: list[pygame.Rect]) -> None:
        # Redraw in memory without clip (pygame 2.6 draws outlines differently under a clip),
        # then push only the regions that changed.
        if dirty:
            screen.blit(background, (0, 0))
            tray.draw(screen)
            pygame.display.update(dirty)

    render()
    pygame.display.flip()
    running: bool = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                redraw_debugger.toggle()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                tray = new_tray()
                render()
                pygame.display.flip()
            else:
                redraw_debugger.begin_event(event)
                push(tray.handle_event(event))
                redraw_debugger.end_event()
        dt_ms: int = clock.tick(60)
        redraw_debugger.begin("update")
        push(tray.update(dt_ms))
        redraw_debugger.end_event()
        redraw_debugger.tick()
    pygame.quit()


if __name__ == "__main__":
    main()
