"""TEMPLATE - the state of a screen, without pygame. Copy it next to the view and rename it.

Rule: everything the screen shows comes from here. The view model holds the state
and the logic; it never imports pygame, so it is tested with plain asserts.
"""

from enum import Enum


class TemplateAction(Enum):
    """What the view has to do after an action of the view model (navigation...)."""

    NONE = "none"
    BACK = "back"


class TemplateViewModel:
    """
    The state of the template screen: a value between MIN_VALUE and MAX_VALUE, and an option.

    Attributes:
        MIN_VALUE, MAX_VALUE (int): The bounds of the value.
        value (int): The current value.
        option_enabled (bool): Whether the option is enabled.

    Methods:
        change_value(self, step: int) -> bool:
            Add step to the value, within the bounds, tell whether it changed.
        toggle_option(self) -> None:
            Enable or disable the option.
        back(self) -> TemplateAction:
            Ask to leave the screen.
    """

    MIN_VALUE: int = 0
    MAX_VALUE: int = 10

    def __init__(self, value: int = 5) -> None:
        """
        Create the state of the screen.

        Args:
            value (int): The initial value, kept within the bounds.
        """
        self.value: int = max(self.MIN_VALUE, min(self.MAX_VALUE, value))
        self.option_enabled: bool = False

    @property
    def value_label(self) -> str:
        """
        Returns:
            str: The value as shown on the screen.
        """
        return f"{self.value} / {self.MAX_VALUE}"

    @property
    def option_label(self) -> str:
        """
        Returns:
            str: The label of the option button.
        """
        return "Option: ON" if self.option_enabled else "Option: OFF"

    @property
    def can_decrease(self) -> bool:
        """
        Returns:
            bool: Whether the value can still go down.
        """
        return self.value > self.MIN_VALUE

    @property
    def can_increase(self) -> bool:
        """
        Returns:
            bool: Whether the value can still go up.
        """
        return self.value < self.MAX_VALUE

    def change_value(self, step: int) -> bool:
        """
        Add step to the value, within the bounds.

        Args:
            step (int): The amount to add (negative to decrease).

        Returns:
            bool: True if the value changed (the view only redraws in that case).
        """
        new_value = max(self.MIN_VALUE, min(self.MAX_VALUE, self.value + step))
        if new_value == self.value:
            return False
        self.value = new_value
        return True

    def toggle_option(self) -> None:
        """Enable or disable the option."""
        self.option_enabled = not self.option_enabled

    def back(self) -> TemplateAction:
        """
        Ask to leave the screen.

        Returns:
            TemplateAction: BACK, the view does the navigation.
        """
        return TemplateAction.BACK
