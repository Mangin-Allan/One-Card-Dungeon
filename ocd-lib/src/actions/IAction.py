from abc import ABC, abstractmethod

from models.board.Board import Board


class IAction(ABC):
    @abstractmethod
    def execute(self, board: Board):
        pass