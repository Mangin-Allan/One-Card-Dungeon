from dataclasses import replace

import pytest
from ocd_lib.ai.BoardFeatures import BoardFeatures
from ocd_lib.ai.FeatureConfig import FeatureConfig
from ocd_lib.factory.PlayerFactory import PlayerFactory
from utils.ascii_map import make_monster
from utils.game_helpers import map_of, new_game, new_player

# Le joueur est loin, derrière un mur : aucun monstre ne peut l'atteindre ce tour
FAR = [
    "P#...",
    ".#...",
    ".#..M",
]
CONFIGS = [FeatureConfig.from_sizes(6, size, 18) for size in (19, 22)] + [FeatureConfig.from_sizes(0, 25, 18)]
CURRENT = FeatureConfig.from_sizes(0, 25, 18)
WITH_SKILL = replace(CURRENT, skill=True)
CONFIGS += [WITH_SKILL, replace(WITH_SKILL, hardest_kill_time=True), replace(WITH_SKILL, remaining_levels=True),
            replace(WITH_SKILL, remaining_levels=True, remaining_damage=True),
            replace(WITH_SKILL, remaining_levels=True, remaining_damage=True, range_skill=True)]


@pytest.mark.parametrize("config", CONFIGS)
def test_the_vectors_have_the_size_of_the_genome_weights(config: FeatureConfig):
    game = new_game([FAR, FAR], make_monster(), new_player())
    features = BoardFeatures(config)

    assert len(features.action_vector(game.board)) == config.action_size
    assert len(features.reward_vector(game.board)) == config.reward_size


def test_a_player_out_of_reach_is_completely_safe_with_full_health():
    game = new_game([FAR], make_monster(range=1, move=1), new_player(hp=10))

    vector = BoardFeatures(FeatureConfig.from_sizes(6, 19, 18)).action_vector(game.board)

    assert vector[0] == 1.0  # PV pleins
    assert vector[6] == 0.0  # aucun dégât immédiat
    assert vector[8] == 1.0  # hors de portée de tous les monstres


def test_a_cleared_room_gives_the_neutral_values_of_the_monster_features():
    game = new_game([FAR], make_monster(), new_player())
    map_of(game).monsters[0].hp = 0

    vector = BoardFeatures(FeatureConfig.from_sizes(0, 25, 18)).action_vector(game.board)

    assert vector[9:] == [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0]


def test_the_next_turn_features_leave_the_player_where_it_is():
    game = new_game([FAR], make_monster(), new_player())
    player = game.board.players[0]

    BoardFeatures(FeatureConfig.from_sizes(0, 25, 18)).action_vector(game.board)

    assert (player.posx, player.posy) == (0, 0)


def test_the_lethal_threat_uses_the_defense_of_the_genome():
    # 2 monstres d'attaque 4 au contact, 3 PV : 8 // 1 = 8 >= 3, mais 8 // (1 + 3.5) = 1 < 3
    game = new_game([["PM", "M."]], make_monster(attack=4, range=2), new_player(hp=3))
    old = BoardFeatures(FeatureConfig.from_sizes(6, 22, 18)).action_vector(game.board)
    new = BoardFeatures(FeatureConfig.from_sizes(0, 25, 18)).action_vector(game.board)

    assert old[21] == 1.0
    assert new[20] == 0.0


@pytest.mark.parametrize(("player_type", "available", "expected"), [
    ("Witch", True, 1.0), ("Witch", False, 0.0), ("PlayerBase", True, 0.0),
])
def test_the_skill_feature_says_if_the_skill_can_still_be_used(player_type: str, available: bool, expected: float):
    player = PlayerFactory.create_default(player_type)
    player.skill_available = available
    game = new_game([FAR], make_monster(), player)

    assert BoardFeatures(WITH_SKILL).action_vector(game.board)[-1] == expected


def test_the_remaining_levels_are_cleared_faster_with_more_attack():
    game = new_game([FAR, FAR, FAR], make_monster(hp=5, defense=4), new_player(attack=1))
    features = BoardFeatures(replace(WITH_SKILL, remaining_levels=True))
    slow = features.reward_vector(game.board)[-1]

    game.board.players[0].attack = 4

    assert features.reward_vector(game.board)[-1] < slow


def test_the_remaining_levels_hurt_less_with_more_defense():
    game = new_game([FAR, FAR, FAR], make_monster(attack=5), new_player(defense=1))
    features = BoardFeatures(replace(WITH_SKILL, remaining_levels=True, remaining_damage=True))
    fragile = features.reward_vector(game.board)[-1]

    game.board.players[0].defense = 4

    assert features.reward_vector(game.board)[-1] < fragile


@pytest.mark.parametrize(("player_type", "expected"), [("Ranger", 3 / 6), ("PlayerBase", 0.0)])
def test_the_range_skill_feature_is_the_chance_to_outrange_the_next_monster(player_type: str, expected: float):
    # Portée 2 face à une portée 5 : il faut un dé de 4, 5 ou 6 pour la dépasser
    game = new_game([FAR, FAR], make_monster(range=5), PlayerFactory.create_default(player_type))
    features = BoardFeatures(replace(WITH_SKILL, range_skill=True))

    assert features.reward_vector(game.board)[-1] == pytest.approx(expected)
