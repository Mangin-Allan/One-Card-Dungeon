from ctypes import ArgumentError

from pydantic import BaseModel, PrivateAttr, computed_field


class Tile(BaseModel):
    """
    A class that store data about a tile.

    Attributes:
        walkable (bool): If a tile is walkable.
        spawn_monster (bool): If a tile spawn a monster.
        spawn_player (bool): If a tile spawn a player.

    Methods:
        None      
    """

    _walkable : bool = PrivateAttr()
    _spawn_monster : bool = PrivateAttr()
    _spawn_player : bool = PrivateAttr()



    def __init__(self, walkable: bool, spawn_monster: bool, spawn_player: bool):
        """
        Create a tile.

        Args:
            walkable (bool): If a tile is walkable.
            spawn_monster (bool): If a tile spawn a monster.
            spawn_player (bool): if a tile spawn a player.

        Raises:
            ArgumentError: If spawn_monster and spawn_player is set at the same time.
        """
        if(spawn_monster and spawn_player):
            raise ArgumentError("A tile can't spawn a monster and a player at the same time.")

        super().__init__()
        
        self._walkable = walkable
        self._spawn_monster = spawn_monster
        self._spawn_player = spawn_player

    
    @computed_field
    @property
    def walkable(self) -> bool:
        """
        If a tile is walkable.

        Returns:
            bool: True if it is walkable, False otherwise.
        """
        return self._walkable
    

    @computed_field
    @property
    def spawn_monster(self) -> bool:
        """
        If a tile spawn a monster.

        Returns:
            bool: True if it spawn a monster, False otherwise.
        """
        return self._spawn_monster
    
    
    @computed_field
    @property
    def spawn_player(self) -> bool:
        """
        If a tile spawn a player.

        Returns:
            bool: True if it spawn a player, False otherwise.
        """
        return self._spawn_player
    




    


