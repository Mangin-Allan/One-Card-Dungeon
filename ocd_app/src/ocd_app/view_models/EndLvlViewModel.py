"""The rewards offered when a level is cleared, independent from pygame."""

from collections.abc import Callable
from dataclasses import dataclass

from ocd_lib.actions.RewardStatAction import RewardStatAction


@dataclass(frozen=True)
class StatRewardOption:
    """Data prepared for a stat upgrade button in EndLvlView."""

    index: int
    key: str
    label: str
    icon_name: str
    delta: tuple[int, int, int, int]
    available: bool = True  # False when the stat is already at its maximum


class EndLvlViewModel:
    """
    Logic and presentation state for the level-cleared reward popup. Independent from Pygame.

    The player chooses one reward: heal, or +1 on one of the four base stats.
    A dead player (multiplayer) can only heal: the heal brings it back for the next floor.

    Attributes:
        current_hp (int): The hp of the player now.
        max_hp (int): The maximum hp of the player.

    Methods:
        title (property) -> str:
            The title of the popup.
        subtitle (property) -> str:
            The text under the title.
        heal_label (property) -> str:
            The text of the heal button, with the hp.
        can_heal (property) -> bool:
            Whether the player has lost hp.
        can_choose_stat (property) -> bool:
            Whether a stat can be chosen: not by a dead player.
        stat_options (property) -> tuple[StatRewardOption, ...]:
            The four stat rewards.
        choose_heal(self) -> None:
            Apply the heal reward.
        choose_stat(self, stat_index: int) -> None:
            Apply a stat reward.
    """

    def __init__(
        self,
        current_hp: int,
        max_hp: int,
        base_stats: tuple[tuple[str, int, str], ...],
        on_heal: Callable[[], None],
        on_upgrade_stat: Callable[[tuple[int, int, int, int]], None],
    ) -> None:
        """
        Create the popup state.

        Args:
            current_hp (int): The hp of the player now.
            max_hp (int): The maximum hp of the player.
            base_stats (tuple[tuple[str, int, str], ...]): For each base stat, its name, value and icon.
            on_heal (Callable[[], None]): Called when the heal is chosen.
            on_upgrade_stat (Callable[[tuple[int, int, int, int]], None]): Called with the +1 delta of the chosen stat.
        """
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
        if not self.can_choose_stat:
            return "You died: heal to come back on the next floor"
        return "Choose a reward before the next floor"

    @property
    def heal_label(self) -> str:
        """The text of the heal button, with the current and maximum hp."""
        return f"Heal (PV: {self.current_hp}/{self.max_hp})"

    @property
    def can_heal(self) -> bool:
        """Whether the heal is useful: the player has lost hp."""
        return self.current_hp < self.max_hp

    @property
    def can_choose_stat(self) -> bool:
        """Whether a stat upgrade can be chosen: a dead player has to heal to come back."""
        return self.current_hp > 0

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
            available = value < RewardStatAction.MAX_BASE_STAT
            options.append(
                StatRewardOption(
                    index=index,
                    key=stat_key,
                    label=f"{stat_key.capitalize()} : {value} {'(+1)' if available else '(max)'}",
                    icon_name=icon_name,
                    delta=delta,
                    available=available,
                )
            )
        return tuple(options)

    def choose_heal(self) -> None:
        """Apply the heal reward."""
        self._on_heal()

    def choose_stat(self, stat_index: int) -> None:
        """
        Apply the +1 stat upgrade for the selected stat index.

        Args:
            stat_index (int): The index of the stat in stat_options.
        """
        option = self.stat_options[stat_index]
        self._on_upgrade_stat(option.delta)