"""Temporary manual display of a random medium-difficulty map."""

from pathlib import Path
from random import randrange

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.surfaces.MapSurface import MapSurface
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Map import Map


class RandomMapDisplayTest:
    """Load and display one random map from the medium difficulty file."""

    PROJECT_ROOT = Path(__file__).parents[2]
    MAP_FILE = (
        PROJECT_ROOT
        / "ocd_lib"
        / "src"
        / "ocd_lib"
        / "loaders"
        / "difficultyLevel"
        / "onePlayer"
        / "DifficultyMapMedium.json"
    )
    ASSETS_DIRECTORY = PROJECT_ROOT / "ocd_app" / "assets"

    def run(self) -> None:
        """Open the selected map until the pygame window is closed."""
        grids = GridLoader().load(str(self.MAP_FILE))
        level_index = randrange(len(grids))
        level = level_index + 1
        game_map = Map(grids[level_index], [])

        pygame.init()
        AssetManager.instance(self.ASSETS_DIRECTORY)
        changed: list[pygame.Rect] = []
        map_surface = MapSurface(game_map, level, changed)
        window = pygame.display.set_mode(map_surface.get_size())
        pygame.display.set_caption(f"Niveau {level}")

        running = True
        map_surface.draw()
        window.blit(map_surface, (0, 0))
        pygame.display.flip()
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    directions = {
                        pygame.K_LEFT: (-1, 0),
                        pygame.K_RIGHT: (1, 0),
                        pygame.K_UP: (0, -1),
                        pygame.K_DOWN: (0, 1),
                    }
                    direction = directions.get(event.key)
                    if direction is not None and game_map.monsters:
                        monster = game_map.monsters[0]
                        new_x = monster.posx + direction[0]
                        new_y = monster.posy + direction[1]
                        if VerifManager.is_valid_movement(
                            monster, new_x, new_y, game_map
                        ):
                            monster.posx = new_x
                            monster.posy = new_y


            if changed:
                tile = map_surface.draw_changed()
                for rect in tile:
                    window.blit(map_surface, rect, rect)
                pygame.display.update(tile)
                changed.clear()

            # changed = map_surface.draw_changed()
            # for rect in changed:
            #     window.blit(map_surface, rect, rect)
            # if changed:
            #     pygame.display.update(changed)

        pygame.quit()


if __name__ == "__main__":
    RandomMapDisplayTest().run()
