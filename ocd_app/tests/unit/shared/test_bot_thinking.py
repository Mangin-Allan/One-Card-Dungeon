"""Tests of the decisions of a bot computed in another process."""

import time
from collections.abc import Callable

from ocd_app.shared.BotThinking import BotThinking
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster

LEVEL = [
    "P....",
    ".....",
    "....M",
]


def game_at_the_dice(dice: tuple[int, int, int]) -> GameManager:
    """A real game of the library on the LEVEL drawing, with the dice rolled, to assign."""
    tiles = [[Tile(True, char == "M", char == "P") for char in row] for row in LEVEL]
    grid = Grid(tiles=tiles, monster=Monster(5, 2, 2, 1, 1, 0, 0, "Goblin"))
    game = GameManager(Board([grid], [PlayerFactory.create_default("PlayerBase")], 0))
    game.execute(DefinedRollDiceAction(0, [dice]))
    game.next()
    return game


def wait_for(decision: Callable[[], list[IAction] | None]) -> list[IAction]:
    """Ask the decision until the process has computed it."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        actions = decision()
        if actions is not None:
            return actions
        time.sleep(0.01)
    raise AssertionError("The bot never decided.")


def described(actions: list[IAction]) -> list[tuple[type, dict[str, object]]]:
    """The actions by value: the ones of the process are new objects."""
    return [(type(action), vars(action)) for action in actions]


def test_the_bot_plays_the_turn_it_planned_with_its_dice():
    game = game_at_the_dice((6, 2, 3))
    thinking = BotThinking(BotPlayer(Genome.default()))
    for action in wait_for(lambda: thinking.dice(game)):
        game.execute(action)
    planned = thinking.bot.planned_turn or []
    game.next()

    turn = wait_for(lambda: thinking.turn(game))

    assert planned
    assert described(turn) == described(planned)
    assert thinking.bot.planned_turn is None

