import json
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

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
    """

    action_weights: tuple[float, ...]
    reward_weights: tuple[float, ...]
    features: FeatureConfig

    DEFAULT_FILE = "simulation_013.json"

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
        return cls.from_dict(json.loads((files("ocd_lib") / "ai" / "genomes" / cls.DEFAULT_FILE).read_text("utf-8")))
