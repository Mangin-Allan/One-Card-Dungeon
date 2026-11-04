from typing import Any, ClassVar

from models.entities.AbcPlayer import AbcPlayer
from models.entities.playerType.Barbare import Barbare
from models.entities.playerType.Paladin import Paladin
from models.entities.playerType.Player_base import PlayerBase
from models.entities.playerType.Ranger import Ranger
from models.entities.playerType.Sorciere import Sorciere


class PlayerFactory:
    """Create concrete players from their serialized representation."""

    _player_types: ClassVar[dict[str, type[AbcPlayer]]] = {
        "Barbare": Barbare,
        "Paladin": Paladin,
        "Ranger": Ranger,
        "Sorciere": Sorciere,
        "PlayerBase": PlayerBase,
    }

    @classmethod
    def create(cls, data: Any) -> AbcPlayer:
        if not isinstance(data, dict):
            raise TypeError("Each player must be represented by a JSON object.")

        player_type: AbcPlayer = data.get("name")
        player_class = cls._player_types.get(player_type) # pyright: ignore[reportArgumentType]
        if player_class is None:
            raise ValueError(f"Unknown player type: {player_type!r}.")

        fields = (
            "pv",
            "max_pv",
            "move",
            "attack",
            "defense",
            "range",
            "posx",
            "posy",
            "moveTotal",
            "attackTotal",
            "defenseTotal",
        )
        try:
            player_values = {field: data[field] for field in fields}
        except KeyError as error:
            raise TypeError(
                f"Each player must contain the '{error.args[0]}' field."
            ) from error

        return player_class(**player_values)
