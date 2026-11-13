"""The rolling animation of the dice, independent from pygame."""

from random import Random


class DiceRollAnimation:
    """
    Make the faces of the dice scroll, then stop each die on its rolled value, one after the other.

    The results are known from the start (the roll is done as soon as the button is clicked):
    the animation only shows random faces before them. A face never shows twice in a row,
    and the faces scroll slower and slower until the die stops.

    Attributes:
        FIRST_STOP_MS (int): When the first die stops, in milliseconds after the roll.
        STOP_GAP_MS (int): The time between the stop of two dice.
        FAST_INTERVAL_MS (int): The time a face is shown at the start of the roll.
        SLOW_INTERVAL_MS (int): The time a face is shown just before the die stops.
        results (tuple[int, ...]): The rolled values, shown when the dice stop.
        faces (list[int]): The face currently shown by each die.
        elapsed_ms (int): The time since the roll.

    Methods:
        advance(self, dt_ms: int) -> list[int]:
            Move the animation forward, get the dice whose face changed.
        is_stopped(self, die: int) -> bool:
            If a die shows its result.
        finished(self) -> bool:
            If every die shows its result.
    """

    FIRST_STOP_MS: int = 700
    STOP_GAP_MS: int = 250
    FAST_INTERVAL_MS: int = 50
    SLOW_INTERVAL_MS: int = 160

    def __init__(self, results: tuple[int, ...], rng: Random | None = None) -> None:
        """
        Start the animation: every die shows a random face.

        Args:
            results (tuple[int, ...]): The rolled values, between 1 and 6.
            rng (Random | None): The random generator of the scrolling faces (given by the tests
                to get the same faces each time). It has no effect on the results.
        """
        self.results: tuple[int, ...] = results
        self._rng: Random = rng if rng is not None else Random()
        self.faces: list[int] = [self._rng.randint(1, 6) for _ in results]
        self.elapsed_ms: int = 0
        self._stop_at: list[int] = [self.FIRST_STOP_MS + index * self.STOP_GAP_MS for index in range(len(results))]
        self._next_change_at: list[int] = [self.FAST_INTERVAL_MS for _ in results]
        self._stopped: list[bool] = [False for _ in results]

    def advance(self, dt_ms: int) -> list[int]:
        """
        Move the animation forward. A long dt (a slow frame) skips the faces it went past.

        Args:
            dt_ms (int): The time since the last call, in milliseconds.

        Returns:
            list[int]: The indices of the dice whose face changed (the ones to redraw).
        """
        self.elapsed_ms += max(0, dt_ms)
        changed: list[int] = []
        for die in range(len(self.results)):
            if self._stopped[die]:
                continue
            previous_face: int = self.faces[die]
            if self.elapsed_ms >= self._stop_at[die]:
                self.faces[die] = self.results[die]
                self._stopped[die] = True
            else:
                while self.elapsed_ms >= self._next_change_at[die]:
                    self.faces[die] = self._other_face(self.faces[die])
                    self._next_change_at[die] += self._interval(die, self._next_change_at[die])
            if self.faces[die] != previous_face:
                changed.append(die)
        return changed

    def is_stopped(self, die: int) -> bool:
        """
        Args:
            die (int): The index of the die.

        Returns:
            bool: True if the die shows its result.
        """
        return self._stopped[die]

    @property
    def finished(self) -> bool:
        """
        Returns:
            bool: True if every die shows its result.
        """
        return all(self._stopped)

    def _interval(self, die: int, at_ms: int) -> int:
        """Return how long a face is shown at a time: longer and longer until the die stops."""
        progress: float = min(1.0, at_ms / self._stop_at[die])
        return round(self.FAST_INTERVAL_MS + (self.SLOW_INTERVAL_MS - self.FAST_INTERVAL_MS) * progress)

    def _other_face(self, face: int) -> int:
        """Return a random face different from the given one."""
        other: int = self._rng.randint(1, 5)
        return other if other < face else other + 1
