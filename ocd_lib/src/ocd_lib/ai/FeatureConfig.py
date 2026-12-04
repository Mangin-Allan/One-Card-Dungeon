from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FeatureConfig:
    """
    Which features a genome was trained with, so that the bot builds the same vectors.

    Attributes:
        level_progress (bool): The action vector has the level progress (removed later: it is the
            same for every action compared in a turn).
        relatives (bool): The action vector has the threat features relative to the monsters
            (threat margin, safe kite, lethal threat).
        next_turn (bool): The action vector has the next turn features (hit, block, kills, escape).
        lethal_mean_defense (bool): The lethal threat uses the mean defense of the next turn
            (defense + mean die), instead of the defense of the current turn.
        placement (bool): The reward vector has the range and move features against the next level.
        dice_weights (int): The number of dice weights at the start of the genome (unused by the bot).
        skill (bool): The action vector has the skill feature (the skill can still be used), and the
            bot uses the skill of its player (a genome trained for one class). Default: False
        hardest_kill_time (bool): The reward vector has the time to kill the monster with the highest
            defense of the remaining levels ("percage" in the genome file). Default: False
        remaining_levels (bool): The reward vector has the mean time to clear each remaining level
            ("etages_restants" in the genome file). Default: False
        remaining_damage (bool): The reward vector has the mean damage per turn of each remaining level
            against the defense of the player ("degats_restants" in the genome file). Default: False
        range_skill (bool): The reward vector has the chance that the range plus the die of the ranger
            skill beats the range of the next monster, 0 for another class ("skill_portee"). Default: False
        duo (bool): A genome trained with two players. The action vector has the partner features
            (alive, health, distance, monsters in its range that it can pierce), and the reward vector
            has the chance that the team (the best of the two) pierces the next monster (see full_threat
            for the threat and the levels to come). Default: False
        full_threat (bool): With a duo genome, the threat counts every monster, as alone, and the levels
            to come keep all their monsters: the duo only adds its features, the meaning of the others
            doesn't change ("menace_totale_duo" in the genome file). Without it (first duo genomes),
            the threat only counts the monsters that target the player and the levels to come share their
            monsters. Default: False
        cooperation (bool): A genome of a couple trained from scratch with two players ("cooperation" in
            the genome file), instead of the partner features of duo. The threat counts every monster, as
            alone (the target of a monster changes as soon as a player moves). The action vector has the
            threat on the partner, the danger for the team, the share of the monsters on the player, the monsters
            both players can hit, the ones the partner can finish, the distance to the partner, and the
            threat on the player again when the partner is dead (to play alone with other weights). The
            reward vector has the team chances to pierce and to tank the next monster, the time for the
            team to clear the next level and how close the stats of the player are to the partner's.
            Default: False

    Methods:
        action_size(self) -> int:
            The size of the action vector.
        reward_size(self) -> int:
            The size of the reward vector.
        from_sizes(cls, dice_size: int, action_size: int, reward_size: int) -> FeatureConfig:
            Guess the features of a genome saved without them, from the size of its vectors.
        from_dict(cls, data: dict[str, Any]) -> FeatureConfig:
            Read the features saved with a genome.
    """

    level_progress: bool
    relatives: bool
    next_turn: bool
    lethal_mean_defense: bool
    placement: bool
    dice_weights: int
    skill: bool = False
    hardest_kill_time: bool = False
    remaining_levels: bool = False
    remaining_damage: bool = False
    range_skill: bool = False
    duo: bool = False
    full_threat: bool = False
    cooperation: bool = False

    # Taille des vecteurs sans les features optionnelles
    BASE_ACTION_SIZE = 18
    BASE_REWARD_SIZE = 14
    # Features du partenaire : vivant, PV, distance, monstres à sa portée
    DUO_ACTION_SIZE = 4
    # Coopération : 7 features du partenaire et de l'équipe, 3 de la menace quand le partenaire est mort
    COOPERATION_ACTION_SIZE = 10
    COOPERATION_REWARD_SIZE = 4

    @property
    def action_size(self) -> int:
        """The size of the action vector."""
        return (
            self.BASE_ACTION_SIZE
            + (1 if self.level_progress else 0)
            + (3 if self.relatives else 0)
            + (4 if self.next_turn else 0)
            + (1 if self.skill else 0)
            + (self.DUO_ACTION_SIZE if self.duo else 0)
            + (self.COOPERATION_ACTION_SIZE if self.cooperation else 0)
        )

    @property
    def reward_size(self) -> int:
        """The size of the reward vector."""
        return (
            self.BASE_REWARD_SIZE
            + (4 if self.placement else 0)
            + (1 if self.hardest_kill_time else 0)
            + (1 if self.remaining_levels else 0)
            + (1 if self.remaining_damage else 0)
            + (1 if self.range_skill else 0)
            + (1 if self.duo else 0)
            + (self.COOPERATION_REWARD_SIZE if self.cooperation else 0)
        )

    @classmethod
    def from_sizes(cls, dice_size: int, action_size: int, reward_size: int) -> "FeatureConfig":
        """
        Guess the features of a genome saved without them, from the size of its vectors.
        The sizes of the past trainings are all different, so they are enough.

        Args:
            dice_size (int): The number of dice weights.
            action_size (int): The number of action weights.
            reward_size (int): The number of reward weights.

        Returns:
            FeatureConfig: The features of the genome.

        Raises:
            ValueError: If the sizes match no known training.
        """
        if reward_size not in (cls.BASE_REWARD_SIZE, cls.BASE_REWARD_SIZE + 4):
            raise ValueError(f"Unknown reward vector size: {reward_size}.")
        placement = reward_size == cls.BASE_REWARD_SIZE + 4
        # 19 : vecteur d'origine ; 22 : + menace relative (sims 011 à 013, ancienne menace mortelle) ;
        # 25 : + prochain tour, sans level_progress (menace mortelle avec la défense moyenne)
        known = {
            19: cls(True, False, False, False, placement, dice_size),
            22: cls(True, True, False, False, placement, dice_size),
            25: cls(False, True, True, True, placement, dice_size),
        }
        if action_size not in known:
            raise ValueError(f"Unknown action vector size: {action_size}.")
        return known[action_size]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FeatureConfig":
        """
        Read the features saved with a genome. The features added later are absent from the older files.

        Args:
            data (dict[str, Any]): The "features" object of the genome file.

        Returns:
            FeatureConfig: The features of the genome.
        """
        return cls(
            level_progress=bool(data["level_progress"]),
            relatives=bool(data["relatives"]),
            next_turn=bool(data["next_turn"]),
            lethal_mean_defense=bool(data["lethal_mean_defense"]),
            placement=bool(data["placement"]),
            dice_weights=int(data["dice_weights"]),
            skill=bool(data.get("skill", False)),
            hardest_kill_time=bool(data.get("percage", False)),
            remaining_levels=bool(data.get("etages_restants", False)),
            remaining_damage=bool(data.get("degats_restants", False)),
            range_skill=bool(data.get("skill_portee", False)),
            duo=bool(data.get("duo", False)),
            full_threat=bool(data.get("menace_totale_duo", False)),
            cooperation=bool(data.get("cooperation", False)),
        )
