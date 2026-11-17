"""The description of a button, independent from pygame."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ButtonModel:
    """
    The description of a button of the popup.

    Attributes:
        action (str): What the button does, "replay" or "menu".
        label (str): The text of the button.
        primary (bool): If the button is the main action of the popup.
    """

    action: str
    label: str
    primary: bool
