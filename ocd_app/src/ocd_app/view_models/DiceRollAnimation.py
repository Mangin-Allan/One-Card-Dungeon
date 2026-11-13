"""The rolling animation of the dice, independent from pygame."""

from random import randint


class DiceRollAnimation:
    """
    Show random faces on the dice at a regular interval, then stop all the dice on their rolled value.

    The results are known from the start (the roll is done as soon as the button is clicked):
    the animation only shows random faces before them.

    Attributes:
        DURATION_MS (int): How long the dice roll, in milliseconds.
        INTERVAL_MS (int): How long a face is shown while the dice roll.
        results (tuple[int, ...]): The rolled values, shown when the dice stop.
        faces (list[int]): The face currently shown by each die.
        elapsed_ms (int): The time since the roll.

    Methods:
        advance(self, dt_ms: int) -> list[int]:
            Move the animation forward, get the dice whose face changed.
        finished(self) -> bool:
            If the dice show their results.
    """

    DURATION_MS: int = 1000
    INTERVAL_MS: int = 80

    def __init__(self, results: tuple[int, ...]) -> None:
        """
        Start the animation: every die shows a random face.

        Args:
            results (tuple[int, ...]): The rolled values, between 1 and 6.
        """
        self.results: tuple[int, ...] = results
        self.elapsed_ms: int = 0
        self.faces: list[int] = self._random_faces()

    def advance(self, dt_ms: int) -> list[int]:
        """
        Move the animation forward: new random faces at each interval, the results once the time is up.

        Args:
            dt_ms (int): The time since the last call, in milliseconds.

        Returns:
            list[int]: The indices of the dice whose face changed (the ones to redraw).
        """
        previous: list[int] = self.faces
        previous_step: int = self.elapsed_ms // self.INTERVAL_MS
        self.elapsed_ms += max(0, dt_ms)
        if self.finished:
            self.faces = list(self.results)
        elif self.elapsed_ms // self.INTERVAL_MS != previous_step:
            self.faces = self._random_faces()
        return [die for die, face in enumerate(self.faces) if face != previous[die]]

    @property
    def finished(self) -> bool:
        """
        Returns:
            bool: True if the time is up: the dice show their results.
        """
        return self.elapsed_ms >= self.DURATION_MS

    def _random_faces(self) -> list[int]:
        """Return a random face (1 to 6, the pips sprites) for each die."""
        return [randint(1, 6) for _ in self.results]
