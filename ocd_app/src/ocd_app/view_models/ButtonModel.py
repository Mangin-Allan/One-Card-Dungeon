from dataclasses import dataclass


@dataclass(frozen=True)
class ButtonModel:
    """
    The description of a button of the popup.

    Attributes:
        action (str): What the button does, "replay" or "menu".
        label (str): The text of the button.
        variant (str): The family of the button, "primary" or "secondary".
    """

    action: str
    label: str
    variant: str
