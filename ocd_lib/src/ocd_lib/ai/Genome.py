import json
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any, ClassVar

from ocd_lib.ai.FeatureConfig import FeatureConfig


@dataclass(frozen=True)
class Genome:
    """
    The weights a trained bot plays with, and the features they were trained on.

    Attributes:
        action_weights (tuple[float, ...]): The weights of the action vector (the turn).
        reward_weights (tuple[float, ...]): The weights of the reward vector (end of level).
        features (FeatureConfig): The features the weights were trained with.

    Methods:
        from_file(cls, path: Path) -> Genome:
            Load a genome written by the training (best_genome.json).
        from_dict(cls, data: dict[str, Any]) -> Genome:
            Read a genome from the content of its file.
        default(cls) -> Genome:
            The genome shipped with the game.
        for_player(cls, player_type: str) -> Genome:
            The genome shipped with the game for a class of player.
        for_duo_player(cls, player_type: str) -> Genome:
            The genome shipped with the game for a class of player in a game with two players.
    """

    action_weights: tuple[float, ...]
    reward_weights: tuple[float, ...]
    features: FeatureConfig

    DEFAULT_FILE = "simulation_013.json"
    # Un génome par variante. Les fichiers correspondent aux meilleures simulations retenues
    # pour le bot du jeu ; le Paladin reste sur le génome sans skill par défaut.
    PLAYER_FILES: ClassVar[dict[str, str]] = {
        "PlayerBase": "simulation_013.json",
        "Barbarian": "simulation_020.json",
        "Witch": "simulation_022.json",
        "Ranger": "simulation_028.json",
    }
    # Génomes entraînés à deux joueurs (mode duo de test_ia), par classe. Une classe sans génome duo
    # joue avec son génome solo.
    DUO_PLAYER_FILES: ClassVar[dict[str, str]] = {}

    @classmethod
    def from_file(cls, path: Path) -> "Genome":
        """
        Load a genome written by the training (best_genome.json).

        Args:
            path (Path): The genome file.

        Returns:
            Genome: The genome.

        Raises:
            ValueError: If the file has unknown vector sizes.
        """
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Genome":
        """
        Read a genome from the content of its file. The features are read from the file,
        or guessed from the sizes of the vectors for a file written before they were saved.

        Args:
            data (dict[str, Any]): The content of the genome file.

        Returns:
            Genome: The genome.

        Raises:
            ValueError: If the vector sizes don't match the features.
        """
        dices = [float(w) for w in data["weights_dices"]]
        action = tuple(float(w) for w in data["weights_action"])
        reward = tuple(float(w) for w in data["weights_reward"])
        if "features" in data:
            features = FeatureConfig.from_dict(data["features"])
        else:
            features = FeatureConfig.from_sizes(len(dices), len(action), len(reward))
        if len(action) != features.action_size or len(reward) != features.reward_size:
            raise ValueError("The genome weights don't match its features.")
        return cls(action, reward, features)

    @classmethod
    def default(cls) -> "Genome":
        """The genome shipped with the game (the best one of the training)."""
        return cls._shipped(cls.DEFAULT_FILE)

    @classmethod
    def for_player(cls, player_type: str) -> "Genome":
        """
        The genome shipped with the game for a class of player: the one trained for it, or the
        default genome for a class without one (it doesn't use the skill).

        Args:
            player_type (str): The name of the class (Barbarian, Witch, Ranger, Paladin, PlayerBase).

        Returns:
            Genome: The genome.
        """
        return cls._shipped(cls.PLAYER_FILES.get(player_type, cls.DEFAULT_FILE))

    @classmethod
    def for_duo_player(cls, player_type: str) -> "Genome":
        """
        The genome shipped with the game for a class of player in a game with two players: the one
        trained in duo for it, or its solo genome while there is none.

        Args:
            player_type (str): The name of the class (Barbarian, Witch, Ranger, Paladin, PlayerBase).

        Returns:
            Genome: The genome.
        """
        if player_type in cls.DUO_PLAYER_FILES:
            return cls._shipped(cls.DUO_PLAYER_FILES[player_type])
        return cls.for_player(player_type)

    @classmethod
    def _shipped(cls, name: str) -> "Genome":
        """A genome shipped with the game, in ocd_lib/ai/genomes."""
        return cls.from_dict(json.loads((files("ocd_lib") / "ai" / "genomes" / name).read_text("utf-8")))
