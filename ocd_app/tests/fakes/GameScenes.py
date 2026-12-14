"""The games the tests of the game screen view models start from."""

from unittest.mock import Mock

from fakes.FakeGameManagerService import FakeGameManagerService
from ocd_app.services.LocalCoopGameManagerService import LocalCoopGameManagerService
from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.BotSpeed import BotSpeed
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateRollDice import StateRollDice


def build_sample_map() -> Map:
    """A 3x3 map: the player at (0, 0) with 4 move points, a wall at (1, 1), the goblin at (2, 2)."""
    tiles = [
        [Tile(True, False, True), Tile(True, False, False), Tile(True, False, False)],
        [Tile(True, False, False), Tile(False, False, False), Tile(True, False, False)],
        [Tile(True, False, False), Tile(True, False, False), Tile(True, True, False)],
    ]
    monster = Monster(5, 2, 2, 1, 1, 2, 2, "Goblin")
    player = PlayerFactory.create_default("PlayerBase")
    player.move_total = 4
    grid = Grid(tiles=tiles, monster=monster)
    return Map(grid=grid, players=[player])


def build_game_manager(current_map: Map | None = None) -> FakeGameManagerService:
    """A solo game on the sample map, at the roll of the dice."""
    return FakeGameManagerService(build_sample_map() if current_map is None else current_map)


def build_game(state_type: type[AbcState]) -> tuple[FakeGameManagerService, GameViewModel]:
    """A solo game in a state, and its screen."""
    gm = build_game_manager()
    gm.set_state(state_type)
    return gm, GameViewModel(gm)


def build_with_audio(state_type: type[AbcState]) -> tuple[FakeGameManagerService, GameViewModel, Mock]:
    """A solo game in a state, and its screen, which plays its sounds in a mock."""
    gm = build_game_manager()
    gm.set_state(state_type)
    audio = Mock()
    return gm, GameViewModel(gm, audio), audio


def build_player_2_game_manager() -> FakeGameManagerService:
    """A game for two seen by player 2."""
    current_map = build_sample_map()
    current_map.players.append(PlayerFactory.create_default("PlayerBase"))
    gm = build_game_manager(current_map)
    gm.index = 1
    return gm


def build_multiplayer_game_manager(state_type: type[AbcState] = StateRollDice) -> FakeGameManagerService:
    """A multiplayer game seen by player 2, in a state."""
    gm = build_player_2_game_manager()
    gm.multiplayer = True
    gm.set_state(state_type)
    return gm


def build_skill_scene(character: str, hp: int = 6) -> tuple[FakeGameManagerService, GameViewModel, Mock]:
    """A player of the given character, with the dice (1, 2, 3) rolled and to assign."""
    current_map = build_sample_map()
    player = PlayerFactory.create_default(character)
    player.hp = hp
    player.dices = (1, 2, 3)
    current_map.players[0] = player
    gm = build_game_manager(current_map)
    gm.set_state(StateAssignDice)
    audio = Mock()
    return gm, GameViewModel(gm, audio), audio


def full_assignment(vm: GameViewModel) -> DiceAssignmentViewModel:
    """The dice 0, 1 and 2 given to the move, the attack and the defense."""
    assignment = vm.turn.new_dice_assignment()
    assignment.assign(0, DiceSlot.MOVE)
    assignment.assign(1, DiceSlot.ATTACK)
    assignment.assign(2, DiceSlot.DEFENSE)
    return assignment


def bot_game(state_type: type[AbcState] = StateRollDice) -> FakeGameManagerService:
    """A solo game played by a bot (a mock driver), in a state."""
    gm = build_game_manager()
    gm.set_state(state_type)
    driver = Mock(spec=BotDriver)
    driver.paused = False
    driver.speed = BotSpeed.NORMAL
    gm.bot_driver = driver
    return gm


def game_with_a_bot_partner(
    game_id: str = "game_bot_3f9a1c2e", character: str = "PlayerBase"
) -> LocalCoopGameManagerService:
    """A real game of the player (player 1) with a bot partner (player 2), at the dice roll."""
    tiles = [[Tile(True, char == "M", char == "P") for char in row] for row in ["P...", "P...", "...M"]]
    grid = Grid(tiles=tiles, monster=Monster(5, 2, 2, 1, 1, 0, 0, "Goblin"))
    players = [PlayerFactory.create_default(character), PlayerFactory.create_default("Ranger")]
    return LocalCoopGameManagerService(
        GameManager(Board([grid], players, 0)), game_id, BotPlayer(Genome.default(), player=1)
    )
