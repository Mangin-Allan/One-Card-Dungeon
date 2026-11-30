"""Tests of the bot that plays the game while the player watches it."""

import time

from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.BotSpeed import BotSpeed
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.state.StateEndLvl import StateEndLvl

LEVEL = [
    "P....",
    ".....",
    "....M",
]
NORMAL = BotSpeed.NORMAL.delay_ms


def new_game(levels: int = 1) -> GameManager:
    """A real game of the library on the LEVEL drawing ('P' player, 'M' monster), at the dice roll."""
    tiles = [[Tile(True, char == "M", char == "P") for char in row] for row in LEVEL]
    monster = Monster(5, 2, 2, 1, 1, 0, 0, "Goblin")
    grids = [Grid(tiles=tiles, monster=monster) for _ in range(levels)]
    return GameManager(Board(grids, [PlayerFactory.create_default("PlayerBase")], 0))


def roll_and_assign(game: GameManager, dice: tuple[int, int, int]) -> None:
    """Roll the given dice and give them to move, attack and defense: the turn of the player starts."""
    game.execute(DefinedRollDiceAction(0, [dice]))
    game.next()
    game.execute(AssignDiceAction(0, 0, 1, 2))
    game.next()


def driver_of(game: GameManager) -> BotDriver:
    return BotDriver(BotPlayer(Genome.default()), game)


def wait_for_step(driver: BotDriver) -> BotStep:
    """Update the driver until its step comes (the dice choice is computed in the background)."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        step = driver.update(NORMAL)
        if step is not None:
            return step
        time.sleep(0.01)
    raise AssertionError("The bot gave no step.")


def test_the_bot_rolls_the_dice_once_its_delay_is_over() -> None:
    driver = driver_of(new_game())

    assert driver.update(NORMAL - 1) is None
    assert driver.update(1) == BotStep(BotStepKind.ROLL)


def test_the_fast_speed_plays_sooner() -> None:
    driver = driver_of(new_game())
    driver.toggle_speed()

    assert driver.speed is BotSpeed.FAST
    assert driver.update(BotSpeed.FAST.delay_ms) == BotStep(BotStepKind.ROLL)


def test_a_paused_bot_does_nothing_until_it_is_resumed() -> None:
    driver = driver_of(new_game())
    driver.toggle_pause()

    assert driver.update(10 * NORMAL) is None
    driver.toggle_pause()
    assert driver.update(NORMAL) is not None


def test_the_bot_waits_while_the_screen_is_not_ready() -> None:
    driver = driver_of(new_game())

    assert driver.update(10 * NORMAL, ready=False) is None
    assert driver.update(NORMAL) is not None


def test_the_bot_assigns_the_rolled_dice() -> None:
    game = new_game()
    game.execute(DefinedRollDiceAction(0, [(6, 2, 3)]))
    game.next()

    step = wait_for_step(driver_of(game))

    assert step.kind is BotStepKind.ASSIGN
    assert isinstance(step.action, AssignDiceAction)


def test_the_turn_is_played_action_by_action_then_ended() -> None:
    game = new_game()
    roll_and_assign(game, (6, 2, 3))
    driver = driver_of(game)
    plan = driver.bot.turn_plan(game)

    steps = [driver.update(NORMAL) for _ in range(len(plan) + 1)]

    kinds = [step.kind if step is not None else None for step in steps]
    assert all(kind in (BotStepKind.MOVE, BotStepKind.ATTACK) for kind in kinds[:-1])
    assert kinds[-1] is BotStepKind.END_TURN


def test_an_abandoned_turn_is_ended_at_the_next_step() -> None:
    game = new_game()
    roll_and_assign(game, (6, 2, 3))
    driver = driver_of(game)

    driver.abandon_turn()

    assert driver.update(NORMAL) == BotStep(BotStepKind.END_TURN)


def test_the_bot_chooses_a_reward_at_the_end_of_the_level() -> None:
    game = new_game(levels=2)
    game.state = StateEndLvl(game.board)

    step = driver_of(game).update(NORMAL)

    assert step is not None and step.kind is BotStepKind.REWARD
    assert isinstance(step.action, (RewardHpAction, RewardStatAction))
