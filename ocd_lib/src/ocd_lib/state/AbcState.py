from abc import ABC, abstractmethod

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
    
    Methods:
        _execute(self, board: Board): Apply this state to the game board.
        next(self, board: Board) -> type[AbcState]:
            Determine the next state from the current board.
        isValidAction(self, action: IAction) -> bool:
            Check whether an action can be executed in the current game state.
        after_action_execution(self, board: Board, action: IAction) -> None:
            Notify the state that an action has been executed successfully.
    """

    def __init__(self, board: Board) -> None:
        """
        Define the interface and lifecycle of a game state.

        Args:
            board (Board): The board whose game state is being changed.
        """
        super().__init__()
        self._execute(board)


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

    @abstractmethod
    def after_action_execution(self, board: Board, action: IAction) -> None:
        """
        Notify the state that an action has been executed successfully.

        Args:
            board: The board containing the current game state.
            action: The action that was executed.
        """