"""Tests of the local game of the player with a bot partner (player 2)."""

import time

from ocd_app.services.LocalCoopGameManagerService import LocalCoopGameManagerService
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice

LEVEL = [
    "P.....",
    "P.....",
    "......",
    ".....M",
]


def new_coop(levels: int = 1) -> LocalCoopGameManagerService:
    tiles = [[Tile(True, char == "M", char == "P") for char in row] for row in LEVEL]
    grids = [Grid(tiles=tiles, monster=Monster(20, 2, 1, 1, 1, 0, 0, "Goblin")) for _ in range(levels)]
    players = [PlayerFactory.create_default("PlayerBase"), PlayerFactory.create_default("PlayerBase")]
    game = GameManager(Board(grids, players, 0))
    return LocalCoopGameManagerService(game, "game", BotPlayer(Genome.default(), player=1))


def partner_plays_until(coop: LocalCoopGameManagerService, state: type[AbcState], timeout: float = 30.0) -> None:
    """Step the partner (as the timer of the screen does) until the game reaches the state."""
    end = time.monotonic() + timeout
    while not isinstance(coop.state(), state):
        assert time.monotonic() < end, f"still in {type(coop.state()).__name__}"
        coop.play_partner_bot()
        time.sleep(0.02)


def test_the_partner_rolls_with_the_player():
    coop = new_coop()

    coop.execute(DefinedRollDiceAction(0, [(3, 3, 3)]))

    assert isinstance(coop.state(), StateAssignDice)
    assert coop.rolled_players == [0, 1]


def test_the_partner_plays_its_turn_after_the_player_then_the_monsters_play():
    coop = new_coop()
    updates: list[int] = []
    coop.set_on_state_updated(lambda: updates.append(1))
    coop.execute(DefinedRollDiceAction(0, [(1, 1, 1)]))
    coop.execute(AssignDiceAction(0, 0, 1, 2))

    partner_plays_until(coop, StatePlayer)
    assert coop.active_player_index == 0
    coop.next()  # fin du tour du joueur
    assert coop.active_player_index == 1
    partner_plays_until(coop, StateMonster)

    assert updates and coop.consume_dirty()


def test_the_screen_can_not_change_the_lists_of_the_turn():
    coop = new_coop()
    coop.execute(DefinedRollDiceAction(0, [(1, 1, 1)]))

    coop.assigned_players.append(0)

    assert coop.assigned_players == []


def test_the_partner_chooses_its_reward_and_the_next_level_starts_with_the_player():
    coop = new_coop(levels=2)
    coop.execute(DefinedRollDiceAction(0, [(1, 1, 1)]))
    coop.execute(AssignDiceAction(0, 0, 1, 2))
    partner_plays_until(coop, StatePlayer)
    current_map = coop.board().current_map
    assert current_map is not None
    current_map.monsters[0].hp = 0
    coop.next()
    assert isinstance(coop.state(), StateEndLvl)
    assert coop.rewarded_players == [1]

    coop.execute(RewardHpAction(0))

    assert isinstance(coop.state(), StateRollDice)
    assert coop.board().current_map_index == 1
    assert coop.rolled_players == [1]


def watched_by_the_screen(coop: LocalCoopGameManagerService) -> LocalCoopGameManagerService:
    """Listen to the players and monsters like the screen does: listeners that cannot be sent to a process."""
    current_map = coop.board().current_map
    for entity in [*coop.board().players, *(current_map.monsters if current_map else [])]:
        entity.add_change_listener(lambda: None)
    return coop


def test_the_partner_plays_a_game_shown_on_screen():
    coop = watched_by_the_screen(new_coop())
    coop.execute(DefinedRollDiceAction(0, [(1, 1, 1)]))
    coop.execute(AssignDiceAction(0, 0, 1, 2))

    partner_plays_until(coop, StatePlayer)
    coop.next()  # fin du tour du joueur
    partner_plays_until(coop, StateMonster)


def test_a_game_saved_while_the_player_is_dead_goes_on_with_the_partner_once_loaded():
    coop = new_coop()
    coop.board().players[0].hp = 0

    loaded = LocalCoopGameManagerService.from_save(coop.serialise(), "game_bot_3f9a1c2e", 1)

    assert loaded.rolled_players == [1]
    assert isinstance(loaded.state(), StateAssignDice)
