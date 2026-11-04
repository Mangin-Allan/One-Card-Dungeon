from abc import ABC, abstractmethod

from interfaces.IAction import IAction


class IGamer(ABC):
    """
    A gamer that chooses the actions to play.

    Attributes:
        None

    Methods:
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
    def selectReward(self) -> IAction:
        """
        Choose the reward to take.

        Returns:
            IAction: The action of the chosen reward.
        """

    @abstractmethod
    def selectAction(self) -> IAction:
        """
        Choose the action to play.

        Returns:
            IAction: The chosen action.
        """

    @abstractmethod
    def selectDice(self) -> IAction:
        """
        Choose the dice to use.

        Returns:
            IAction: The action of the chosen dice.
        """

    @abstractmethod
    def rollDice(self) -> IAction:
        """
        Roll the dice.

        Returns:
            IAction: The action of the dice roll.
        """
