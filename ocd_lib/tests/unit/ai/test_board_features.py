import pytest
from ocd_lib.ai.BoardFeatures import BoardFeatures
from ocd_lib.ai.FeatureConfig import FeatureConfig
from utils.ascii_map import make_monster
from utils.game_helpers import map_of, new_game, new_player

# Le joueur est loin, derrière un mur : aucun monstre ne peut l'atteindre ce tour
FAR = [
    "P#...",
    ".#...",
    ".#..M",
]
CONFIGS = [FeatureConfig.from_sizes(6, size, 18) for size in (19, 22)] + [FeatureConfig.from_sizes(0, 25, 18)]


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
