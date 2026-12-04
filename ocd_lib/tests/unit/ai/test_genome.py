from typing import Any

import pytest
from ocd_lib.ai.FeatureConfig import FeatureConfig
from ocd_lib.ai.Genome import Genome


def genome_data(dice: int, action: int, reward: int) -> dict[str, Any]:
    return {"weights_dices": [0.0] * dice, "weights_action": [0.1] * action, "weights_reward": [0.2] * reward}


@pytest.mark.parametrize(
    ("action", "relatives", "next_turn", "level_progress"),
    [(19, False, False, True), (22, True, False, True), (25, True, True, False)],
)
def test_the_features_are_guessed_from_the_sizes_of_an_old_genome(
    action: int, relatives: bool, next_turn: bool, level_progress: bool
):
    features = Genome.from_dict(genome_data(6, action, 18)).features

    assert (features.relatives, features.next_turn, features.level_progress) == (relatives, next_turn, level_progress)
    assert features.action_size == action


def test_the_genomes_with_the_threat_features_before_the_next_turn_use_the_old_lethal_threat():
    assert not FeatureConfig.from_sizes(6, 22, 18).lethal_mean_defense
    assert FeatureConfig.from_sizes(0, 25, 18).lethal_mean_defense


def test_the_placement_features_are_guessed_from_the_reward_size():
    assert not FeatureConfig.from_sizes(6, 19, 14).placement
    assert FeatureConfig.from_sizes(6, 19, 18).placement


@pytest.mark.parametrize(("action", "reward"), [(20, 18), (19, 15)])
def test_unknown_sizes_are_refused(action: int, reward: int):
    with pytest.raises(ValueError):
        Genome.from_dict(genome_data(6, action, reward))


def test_the_features_saved_with_a_genome_are_used():
    data = genome_data(0, 18, 14) | {
        "features": {
            "level_progress": False, "relatives": False, "next_turn": False,
            "lethal_mean_defense": True, "placement": False, "dice_weights": 0,
        }
    }

    genome = Genome.from_dict(data)

    assert genome.features.action_size == 18
    assert genome.action_weights == (0.1,) * 18


def test_weights_that_do_not_match_the_saved_features_are_refused():
    data = genome_data(0, 25, 18) | {
        "features": {
            "level_progress": True, "relatives": False, "next_turn": False,
            "lethal_mean_defense": False, "placement": True, "dice_weights": 0,
        }
    }

    with pytest.raises(ValueError):
        Genome.from_dict(data)


def test_the_features_added_later_are_absent_from_an_older_genome_file():
    features = Genome.default().features

    assert not features.skill and not features.hardest_kill_time and not features.remaining_levels
    assert not features.remaining_damage and not features.range_skill


@pytest.mark.parametrize("player_type", ["PlayerBase", "Paladin"])
def test_a_class_without_its_own_genome_plays_with_the_default_one(player_type: str):
    assert Genome.for_player(player_type) == Genome.default()


@pytest.mark.parametrize("player_type", ["Barbarian", "Witch", "Ranger"])
def test_a_class_with_a_skill_plays_with_the_genome_trained_with_it(player_type: str):
    genome = Genome.for_player(player_type)

    assert genome.features.skill
    assert len(genome.action_weights) == genome.features.action_size


def test_the_default_genome_is_the_one_of_simulation_13():
    genome = Genome.default()

    assert genome.features == FeatureConfig.from_sizes(6, 22, 18)
    assert len(genome.action_weights) == 22


def test_each_player_of_a_couple_takes_the_genome_of_its_seat():
    data = {**genome_data(0, 25, 18), "joueurs": [genome_data(0, 25, 18), {**genome_data(0, 25, 18), "weights_action": [0.3] * 25}]}

    opener, finisher = Genome.from_couple(data, 0), Genome.from_couple(data, 1)

    assert opener.action_weights == (0.1,) * 25
    assert finisher.action_weights == (0.3,) * 25


def test_a_file_with_a_single_genome_is_read_as_is_for_every_seat():
    data = genome_data(0, 25, 18)

    assert Genome.from_couple(data, 1) == Genome.from_dict(data)


@pytest.mark.parametrize("player_type", ["PlayerBase", "Paladin", "Barbarian", "Witch", "Ranger"])
def test_the_classes_with_a_couple_play_the_duo_couple_trained_together(player_type: str):
    opener, finisher = Genome.for_duo_player(player_type, 0), Genome.for_duo_player(player_type, 1)

    assert opener.features.cooperation and finisher.features.cooperation
    assert opener != finisher  # l'ouvreur et le finisseur ont chacun leur stratégie


def test_a_class_without_duo_couple_plays_with_its_solo_genome_on_both_seats(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(Genome, "DUO_PLAYER_FILES", {})

    assert Genome.for_duo_player("Ranger", 0) == Genome.for_duo_player("Ranger", 1) == Genome.for_player("Ranger")
