import copy
from abc import ABC, abstractmethod
from ctypes import ArgumentError
from typing import Self

from ocd_lib.actions.interfaces.IReversibleAction import IReversibleAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board


class AbcState(ABC):
    """
    Define the interface and lifecycle of a game state.

    A concrete state represents one phase of the game and determines which
    actions are allowed during that phase. When a state is instantiated, its
    :meth:`_execute` method is called immediately so that it can apply the
    state change to the board. The :meth:`next` method evaluates the
    board and determines which state should follow it.

    Subclasses must implement both :meth:`_execute`, which applies the state
    to a board, and :meth:`isValidAction`, which checks whether an action can
    be executed in that state.

    Attributes:
        past_actions (list[IAction]): A list that represents the actions that have been successfully executed.
    
    Methods:
        _execute(self, board: Board): Apply this state to the game board.
        next(self, board: Board) -> type[AbcState]:
            Determine the next state from the current board.
        isValidAction(self, action: IAction) -> bool:
            Check whether an action can be executed in the current game state.
        after_action_execution(self, board: Board, action: IAction) -> None:
            Notify the state that an action has been executed successfully.
        reverse(self, board: Board, number: int = -1):
            Allow the user to reverse action that he have executed.
    """

    

    def __init__(self, board: Board) -> None:
        """
        Define the interface and lifecycle of a game state.

        Args:
            board (Board): The board whose game state is being changed.
        """
        super().__init__()
        self._execute(board)
        self.past_actions: list[IAction] = []

    def copy_for_simulation(self) -> Self:
        """
        Copy the state to play a move in advance (the bot), without running it again on a board.
        A state that keeps lists (who rolled, who was rewarded) copies them too.

        Returns:
            Self: The copy of the state.
        """
        return copy.copy(self)


    @abstractmethod
    def _execute(self, board: Board):
        """
        Apply this state to the game board.

        This method is called by :meth:`__init__` as soon as the state is
        created. It is responsible for performing every state-specific
        operation required by the transition: updating the board, applying
        the consequences of the state change, and preparing the game for
        this state.

        Args:
            board: The board whose game state is being changed.
        """
    
    @abstractmethod 
    def next(self, board: Board) -> type["AbcState"]:
        """
        Determine the next game state from the current board.

        Implementations inspect the board after the current state has been
        executed and return the state class that should be entered next.

        Args:
            board: The board containing the current game state.

        Returns:
            The class of the next game state.
        """

    @abstractmethod
    def isValidAction(self, action: IAction) -> bool:
        """
        Check whether an action can be executed in the current game state.

        This method only validates the action against the rules and context
        of this state. It does not execute the action or change the board.

        Args:
            action: The action to validate.

        Returns:
            ``True`` if the action is allowed in this state; otherwise,
            ``False``.
        """

    def after_action_execution(self, board: Board, action: IAction) -> None:
        """
        Notify the state that an action has been executed successfully.
        When redefined, the new methode should always call this one by using super()

        Args:
            board: The board containing the current game state.
            action: The action that was executed.
        """
        self.past_actions.append(action)

    def can_reverse(self, player: int, number: int = -1) -> bool:
        """
        Tell if the action(s) can be reversed.

        Args:
            player: The player that is willing to undo the action
            number: The number of action, if -1 it will reverse all actions. default : -1
        
        Returns:
            bool: If it can be reversed.
        """
        if number < -1:
            raise ArgumentError("Can't reverse a negative amount of actions.")
        if number > len(self.past_actions) or len(self.past_actions) == 0:
            return False
        
        if number == -1:
            number = len(self.past_actions)

        for action in self.past_actions[:-number-1:-1]:
            if not isinstance(action,IReversibleAction) or action.player != player:
                return False

        return True

    def reverse(self, board: Board, number: int = -1):
        """
        Allow the user to reverse action that he have executed.
        It will reverse from the last one to the old one.

        Args:
            board: The board containing the current game state.
            number: The number of action, if -1 it will reverse all actions. default : -1
        """
        if number < -1:
            raise ArgumentError("Can't reverse a negative amount of actions.")
        if number > len(self.past_actions):
            raise ArgumentError("Can't reverse more action than executed.")
        
        if number == -1:
            number = len(self.past_actions)

        if board.current_map is None:
            raise RuntimeError("The current map of the board is unexpectedly None")

        for action in self.past_actions[:-number-1:-1].copy():
            if not isinstance(action, IReversibleAction):
                raise TypeError(f"Can't reverse action {action.__class__.__name__}")

            action.reverse(board.current_map)
            self.past_actions.remove(action)


        
