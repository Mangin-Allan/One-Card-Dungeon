from abc import ABC, abstractmethod

from interfaces.IAction import IAction
from interfaces.IActionError import IActionError
from interfaces.IAssigneDiceAction import IAssigneDiceAction
from interfaces.IRewardAction import IRewardAction
from interfaces.IRollDiceAction import IRollDiceAction


class IGamer(ABC):
    """
    A gamer that chooses the actions to play.

    Attributes:
        None

    Methods:
        game_ended(self, win: bool) -> None:
            Notify when the game ended.
        selectReward(self) -> IAction:
            Choose the reward to take.
        selectAction(self) -> IAction:
            Choose the action to play.
        selectDice(self) -> IAction:
            Choose the dice to use.
        rollDice(self) -> IAction:
            Roll the dice.
    """

    @abstractmethod
    def action_error(self, error: IActionError) -> None:
        """
        Notify when an error occure in the action execution.

        Args:
            error (IActionError): The error that occurred.
        """

    @abstractmethod
    def game_ended(self, win: bool, level: int) -> None:
        """
        Notify when the game ended.

        Args:
            win (bool): If the game is won.
            level (int): The level where the game ended.
        """

    @abstractmethod
    def selectReward(self) -> IRewardAction:
        """
        Choose the reward to take.
        It also tell that the level in ended.

        Returns:
            IAction: The action of the chosen reward.
        """

    @abstractmethod
    def selectAction(self) -> IAction | None:
        """
        Choose the action to play.

        Returns:
            IAction: The chosen action.
            None: When to stop choosing actions;
        """

    @abstractmethod
    def selectDice(self) -> IAssigneDiceAction:
        """
        Choose the dice to use.

        Returns:
            IAction: The action of the chosen dice.
        """

    @abstractmethod
    def rollDice(self) -> IRollDiceAction:
        """
        Roll the dice.

        Returns:
            IAction: The action of the dice roll.
        """
