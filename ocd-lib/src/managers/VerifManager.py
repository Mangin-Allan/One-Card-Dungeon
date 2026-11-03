from models.board.Map import Map
from models.entities.AbcEntity import AbcEntity
from pydantic import BaseModel


class VerifManager(BaseModel):
    """
    A class to manage verification processes.

    Attributes:
        None

    Methods:
        is_in_range(entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
            Check whether the entity1 can see Entity2.

        is_valid_movement(entity: AbcEntity, new_x: int, new_y: int, map: Map) -> bool:
            Check whether the entity can move to the specified position.        
    """

    def is_in_range(
        self, entity1: AbcEntity, entity2: AbcEntity, map: Map
    ) -> bool:
        """
        Check whether the entity1 can see Entity2.
        Orthogonal steps cost two range points and diagonal steps cost three.

        Args:
            entity1 (AbcEntity): The first entity.
            entity2 (AbcEntity): The second entity.
            map (Map): The game map.

        Returns:
            bool: True if entity2 is within the range of entity1, False otherwise.
        """
        tiles = map.grid.tiles

        x1, y1 = entity1.posx, entity1.posy
        x2, y2 = entity2.posx, entity2.posy


        delta_x = abs(x2 - x1)
        delta_y = abs(y2 - y1)
        distance = min(delta_x, delta_y) * 3 + abs(delta_x - delta_y) * 2
        if distance > entity1.range:
            return False

        current_x, current_y = x1, y1
        error = delta_x - delta_y
        step_x = 1 if x1 < x2 else -1
        step_y = 1 if y1 < y2 else -1

        while True:
            if not tiles[current_x][current_y].walkable:
                return False
            if (current_x, current_y) == (x2, y2):
                return True

            double_error = 2 * error
            if double_error > -delta_y:
                error -= delta_y
                current_x += step_x
            if double_error < delta_x:
                error += delta_x
                current_y += step_y


    def is_valid_movement(self, entity: AbcEntity, new_x: int, new_y: int, map: Map) -> bool:
        """
        Check whether the entity can move to the specified position.
        The movement is valid if the target position is within the entity's movement range
        and the target tile is walkable.

        Args:
            entity (AbcEntity): The entity to check movement for.
            new_x (int): The x-coordinate of the target position.
            new_y (int): The y-coordinate of the target position.
            map (Map): The game map.

        Returns:
            bool: True if the movement is valid, False otherwise.
        """
        tiles = map.grid.tiles

        # Check if the target position is within the grid boundaries
        if not (0 <= new_x < len(tiles) and 0 <= new_y < len(tiles[0])):
            return False

        delta_x = abs(new_x - entity.posx)
        delta_y = abs(new_y - entity.posy)
        distance = min(delta_x, delta_y) * 3 + abs(delta_x - delta_y) * 2

        return distance <= entity.move and tiles[new_x][new_y].walkable