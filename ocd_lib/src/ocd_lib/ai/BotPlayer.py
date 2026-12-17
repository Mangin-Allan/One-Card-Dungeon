from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.ai.Genome import Genome
from ocd_lib.ai.TurnPlanner import TurnPlanner
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.managers.GameManager import GameManager


class BotPlayer:
    """
    A trained bot that plays one player of the game, one decision at a time.
    The turn played is the one planned when the dice were assigned: choose_dice keeps it,
    turn_plan gives it back once, or plans the turn again if the dice were not chosen by the bot
    or if the board changed meanwhile (the partner played first).

    Attributes:
        planner (TurnPlanner): The decisions of the bot.
        player (int): The index of the player played by the bot.
        planned_turn (list[IAction] | None): The turn planned with the dice, None if there is none.
        planned_on (tuple[object, ...] | None): Where everyone stood when the turn was planned.

    Methods:
        roll_dice(self) -> IAction:
            The action that rolls the dice.
        choose_dice(self, game: GameManager) -> list[IAction]:
            The actions of the dice phase: the skill used with the dice, then their assignment.
        turn_plan(self, game: GameManager) -> list[IAction]:
            The moves and attacks of the turn.
        choose_reward(self, game: GameManager) -> IAction | None:
            The reward of the end of the level.
        remember_plan(self, plan: list[IAction], game: GameManager) -> None:
            Keep the turn planned with the dice (computed elsewhere) for turn_plan.
    """

    def __init__(self, genome: Genome, player: int = 0) -> None:
        """
        Create a bot.

        Args:
            genome (Genome): The weights the bot plays with.
            player (int): The index of the player played by the bot. Default: 0
        """
        self.planner = TurnPlanner(genome)
        self.player = player
        self.planned_turn: list[IAction] | None = None
        self.planned_on: tuple[object, ...] | None = None

    def roll_dice(self) -> IAction:
        """The action that rolls the dice of the bot."""
        return RollDiceAction(self.player)

    def choose_dice(self, game: GameManager) -> list[IAction]:
        """
        The actions of the dice phase whose turn ends best; its turn is kept for turn_plan.
        It is the assignment of the dice, after the ranger's skill if the bot uses it. A roll of the
        dice again (witch, barbarian) comes alone: the new dice are chosen at the next call.

        Args:
            game (GameManager): The game, in the dice assignment state.

        Returns:
            list[IAction]: The actions, in their order, empty if none is allowed.
        """
        actions, plan = self.planner.choose_dice(game, self.player)
        self.remember_plan(plan, game)
        return actions

    def remember_plan(self, plan: list[IAction], game: GameManager) -> None:
        """
        Keep the turn planned with the dice for turn_plan, with where everyone stands now.

        Args:
            plan (list[IAction]): The moves and attacks planned.
            game (GameManager): The game, in the dice assignment state.
        """
        self.planned_turn = plan
        self.planned_on = TurnPlanner.positions_key(game.board)

    def turn_plan(self, game: GameManager) -> list[IAction]:
        """
        The moves and attacks of the turn: the turn planned with the dice, or a new plan.

        Args:
            game (GameManager): The game, in the player state.

        Returns:
            list[IAction]: The actions to play, in order (maybe empty).
        """
        planned, self.planned_turn = self.planned_turn, None
        if planned is not None and self.planned_on == TurnPlanner.positions_key(game.board):
            return planned
        if TurnPlanner.room_cleared(game):
            return []
        return self.planner.plan_turn(game, self.player)

    def choose_reward(self, game: GameManager) -> IAction | None:
        """
        The reward of the end of the level.

        Args:
            game (GameManager): The game, in the end of level state.

        Returns:
            IAction | None: The reward, None if none is allowed.
        """
        return self.planner.choose_reward(game, self.player)
