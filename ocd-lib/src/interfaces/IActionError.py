from abc import ABC, abstractmethod


class IActionError(ABC):
    """
    An interface that represent the errors that ocures in the action execution.

    Methods:
        get_info(self) -> str:
            Get More information about the error.
    """

    @abstractmethod
    def get_info(self) -> str:
        """
        Get More information about the error.

        Returns:
            str: information about the error.
        """
        pass