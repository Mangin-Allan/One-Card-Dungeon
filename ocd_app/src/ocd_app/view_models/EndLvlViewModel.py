from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class StatRewardOption:
    """Data prepared for a stat upgrade button in EndLvlView."""

    index: int
    key: str
    label: str
    icon_name: str
    delta: tuple[int, int, int, int]


class EndLvlViewModel:
    """
    Logic and presentation state for the level-cleared reward popup.
    Independent from Pygame.
    """

    def __init__(
        self,
        current_hp: int,
        max_hp: int,
        base_stats: tuple[tuple[str, int, str], ...],
        on_heal: Callable[[], None],
        on_upgrade_stat: Callable[[tuple[int, int, int, int]], None],
    ) -> None:
        self.current_hp = current_hp
        self.max_hp = max_hp
        self._base_stats = base_stats
        self._on_heal = on_heal
        self._on_upgrade_stat = on_upgrade_stat

    @property
    def title(self) -> str:
        return "LEVEL CLEARED"

    @property
    def subtitle(self) -> str:
        return "Choose a reward before the next floor"

    @property
    def heal_label(self) -> str:
        return f"Heal (PV: {self.current_hp}/{self.max_hp})"

    @property
    def can_heal(self) -> bool:
        return self.current_hp < self.max_hp

    @property
    def stat_options(self) -> tuple[StatRewardOption, ...]:
        """Prepare the 4 base stat reward options with their +1 delta tuple."""
        options: list[StatRewardOption] = []
        for index, (stat_key, value, icon_name) in enumerate(self._base_stats):
            delta = (
                1 if index == 0 else 0,
                1 if index == 1 else 0,
                1 if index == 2 else 0,
                1 if index == 3 else 0,
            )
            options.append(
                StatRewardOption(
                    index=index,
                    key=stat_key,
                    label=f"{stat_key.capitalize()} : {value} (+1)",
                    icon_name=icon_name,
                    delta=delta,
                )
            )
        return tuple(options)

    def choose_heal(self) -> None:
        """Apply the heal reward."""
        self._on_heal()

    def choose_stat(self, stat_index: int) -> None:
        """Apply the +1 stat upgrade for the selected stat index."""
        option = self.stat_options[stat_index]
        self._on_upgrade_stat(option.delta)