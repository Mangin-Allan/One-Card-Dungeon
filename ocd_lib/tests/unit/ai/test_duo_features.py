from dataclasses import replace

import pytest
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.ai.BoardFeatures import BoardFeatures
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.FeatureConfig import FeatureConfig
from ocd_lib.ai.Genome import Genome
from ocd_lib.ai.TurnPlanner import TurnPlanner
from ocd_lib.state.StateEndLvl import StateEndLvl
from utils.ascii_map import make_monster
from utils.game_helpers import map_of, new_game, new_player, roll_and_assign

SOLO = replace(FeatureConfig.from_sizes(0, 25, 18), skill=True)
# Le monstre est collé au joueur 2 (en bas), loin du joueur 1
APART = [
    "P......",
    ".......",
    ".......",
    "......P",
    "......M",
]


def test_the_second_player_plans_its_own_moves():
    game = new_game([APART], make_monster(), new_player(), new_player())
    roll_and_assign(game, (4, 1, 1))
    game.board.players[1].move_total = 4

    plan = TurnPlanner(Genome.default()).plan_turn(game, 1)

    assert plan and all(getattr(action, "player", None) == 1 for action in plan)


def test_a_dead_player_only_takes_the_heal_at_the_end_of_the_level():
    game = new_game([APART, APART], make_monster(), new_player(), new_player())
    map_of(game).monsters[0].hp = 0
    game.board.players[1].hp = 0
    game.state = StateEndLvl(game.board)

    actions = TurnPlanner.possible_actions(game, 1)

    assert len(actions) == 1 and isinstance(actions[0], RewardHpAction)


def test_the_planned_turn_is_planned_again_once_the_partner_moved():
    game = new_game([APART], make_monster(), new_player(), new_player())
    bot = BotPlayer(Genome.default(), player=1)
    roll_and_assign(game, (4, 1, 1))
    stale = [MoveAction(1, 6, 0)]
    bot.remember_plan(stale, game)

    game.execute(MoveAction(0, 1, 0))

    assert bot.turn_plan(game) is not stale


# Génomes de couple entraînés à deux : vecteur « cooperation »
COOPERATION = replace(SOLO, cooperation=True)


def test_a_cooperation_genome_has_ten_more_action_weights_and_four_more_reward_weights():
    assert COOPERATION.action_size == SOLO.action_size + 10
    assert COOPERATION.reward_size == SOLO.reward_size + 4


def test_the_cooperation_is_read_from_the_genome_file():
    data = {
        "level_progress": False, "relatives": True, "next_turn": True, "lethal_mean_defense": True,
        "placement": True, "dice_weights": 0,
    }

    assert not FeatureConfig.from_dict(data).cooperation
    assert FeatureConfig.from_dict({**data, "cooperation": True}).cooperation


def test_a_cooperation_genome_sees_the_threat_as_alone():
    game = new_game([APART], make_monster(move=20, range=1), new_player(), new_player())

    solo = BoardFeatures(SOLO).action_vector(game.board, 0)
    cooperation = BoardFeatures(COOPERATION).action_vector(game.board, 0)

    assert cooperation[: len(solo)] == solo  # la cible d'un monstre change dès qu'un joueur bouge


def test_the_threat_on_the_partner_and_the_share_of_the_monsters():
    game = new_game([APART], make_monster(attack=50, move=20, range=1), new_player(), new_player())

    partner_threat, partner_lethal, team_lethal, targeted_share = BoardFeatures(COOPERATION).action_vector(
        game.board, 0
    )[-10:-6]

    assert partner_threat == 1.0 and partner_lethal == 1.0
    assert team_lethal == 1.0  # le monstre peut atteindre les deux joueurs
    assert targeted_share == 0.0  # le joueur 2 est le plus proche


def test_the_partner_can_finish_a_wounded_monster_in_its_range():
    game = new_game([APART], make_monster(hp=1, defense=2), new_player(), new_player(attack=1))

    shared_targets, finishers, distance = BoardFeatures(COOPERATION).action_vector(game.board, 0)[-6:-3]

    assert shared_targets == 0.0  # hors de portée du joueur 1
    assert finishers == 0.25  # 1 PV x 2 de défense <= 1 + 3,5
    assert 0.0 < distance <= 1.0


def test_alone_the_player_sees_its_own_threat_again():
    game = new_game([APART], make_monster(attack=50, move=20, range=1), new_player(), new_player())
    game.board.players[1].hp = 0

    vector = BoardFeatures(COOPERATION).action_vector(game.board, 0)

    assert vector[-4:-3] == [1.0]  # partenaire mort : distance à 1
    assert vector[-3:] == [vector[6], vector[7], 1.0]  # le monstre vient sur lui, riposte mortelle
    assert vector[-8] == 1.0  # seul, sa mort est celle de l'équipe


def test_the_team_tanks_with_the_best_defense_of_the_two_players():
    game = new_game([APART, APART], make_monster(attack=5), new_player(defense=1), new_player(defense=5))

    _, tank, _, _ = BoardFeatures(COOPERATION).reward_vector(game.board, 0)[-4:]

    assert tank == 1.0  # le partenaire encaisse à coup sûr (5 + dé > 5)


def test_the_build_similarity_compares_the_stats_of_the_players():
    same = new_game([APART, APART], make_monster(), new_player(attack=4), new_player(attack=4))
    opposite = new_game(
        [APART, APART], make_monster(), new_player(attack=4, defense=1), new_player(attack=1, defense=4)
    )

    assert BoardFeatures(COOPERATION).reward_vector(same.board, 0)[-1] == pytest.approx(1.0)
    assert BoardFeatures(COOPERATION).reward_vector(opposite.board, 0)[-1] < 0.0
