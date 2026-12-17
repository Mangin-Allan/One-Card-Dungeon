from typing import Any, ClassVar, cast

from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.playerType.Barbarian import Barbarian
from ocd_lib.models.entities.playerType.Paladin import Paladin
from ocd_lib.models.entities.playerType.Player_base import PlayerBase
from ocd_lib.models.entities.playerType.Ranger import Ranger
from ocd_lib.models.entities.playerType.Witch import Witch


class PlayerFactory:
    """Create concrete players from their serialized representation."""

    _player_types: ClassVar[dict[str, type[AbcPlayer]]] = {
        "Barbarian": Barbarian,
        "Paladin": Paladin,
        "Ranger": Ranger,
        "Witch": Witch,
        "PlayerBase": PlayerBase,
    }

    @classmethod
    def available_types(cls) -> list[str] :
        return list(cls._player_types.keys())

    @classmethod
    def create(cls, data: object) -> AbcPlayer:
        if not isinstance(data, dict):
            raise TypeError("Each player must be represented by a JSON object.")
        data = cast(dict[str, Any], data)

        player_type = data.get("name")
        if not isinstance(player_type, str):
            raise TypeError("Each player must contain a string 'name' field.")
        player_class = cls._player_types.get(player_type)
        if player_class is None:
            raise ValueError(f"Unknown player type: {player_type!r}.")

        fields = (
            "hp",
            "max_hp",
            "move",
            "attack",
            "defense",
            "range",
            "posx",
            "posy",
            "move_total",
            "attack_total",
            "defense_total",
        )
        try:
            player_values: dict[str, Any] = {
                field: data[field] for field in fields
            }
        except KeyError as error:
            raise TypeError(
                f"Each player must contain the '{error.args[0]}' field."
            ) from error

        player = player_class(**player_values)
        # A save keeps whether the skill was used (once per level for some players)
        skill_available = data.get("skill_available", True)
        if not isinstance(skill_available, bool):
            raise TypeError("The 'skill_available' field of a player must be a boolean.")
        player.skill_available = skill_available
        return player

    @classmethod
    def create_default(cls, player_type: str) -> AbcPlayer:
        """Create a new player with the default starting statistics."""
        return cls.create(
            {
                "name": player_type,
                "hp": 6,
                "max_hp": 6,
                "move": 1,
                "attack": 1,
                "defense": 1,
                "range": 2,
                "posx": 0,
                "posy": 0,
                "move_total": 1,
                "attack_total": 1,
                "defense_total": 1,
            }
        )
