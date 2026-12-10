"""The rewards offered when a level is cleared, independent from pygame."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_lib.actions.RewardStatAction import RewardStatAction


@dataclass(frozen=True)
class StatRewardOption:
    """Data prepared for a stat upgrade button of the rewards popup."""

    index: int
    key: str
    value: int
    delta: tuple[int, int, int, int]
    available: bool = True  # False when the stat is already at its maximum


class EndLvlViewModel:
    """
    Logic and presentation state for the level-cleared reward popup. Independent from Pygame.

    The player chooses one reward: heal, or +1 on one of the four base stats.
    A dead player (multiplayer) can only heal: the heal brings it back for the next floor.

    Once the reward is chosen (by the player or by the bot), ``on_chosen`` tells the game screen,
    which closes the popup.

    Attributes:
        current_hp (int): The hp of the player now.
        max_hp (int): The maximum hp of the player.
        on_chosen (Callable[[], object]): Called once the reward is chosen.

    Methods:
        can_heal (property) -> bool:
            Whether the player has lost hp.
        can_choose_stat (property) -> bool:
            Whether a stat can be chosen: not by a dead player.
        stat_options (property) -> tuple[StatRewardOption, ...]:
            The four stat rewards.
        choose_heal(self) -> None:
            Apply the heal reward, then close the popup.
        choose_stat(self, stat_index: int) -> None:
            Apply a stat reward, then close the popup.
        is_bot_choice (property) -> bool:
            Whether the bot chooses the reward.
        update_bot(self, dt_ms: int) -> bool:
            Let the bot choose the reward once its delay is over.
        on_bot_step(self) -> bool:
            Let the bot choose at the tick of its timer.
    """

    def __init__(
        self,
        current_hp: int,
        max_hp: int,
        base_stats: tuple[tuple[str, int], ...],
        on_heal: Callable[[], None],
        on_upgrade_stat: Callable[[tuple[int, int, int, int]], None],
        bot_driver: BotDriver | None = None,
        on_chosen: Callable[[], object] = lambda: None,
    ) -> None:
        """
        Create the popup state.

        Args:
            current_hp (int): The hp of the player now.
            max_hp (int): The maximum hp of the player.
            base_stats (tuple[tuple[str, int], ...]): For each base stat, its name and value.
            on_heal (Callable[[], None]): Called when the heal is chosen.
            on_upgrade_stat (Callable[[tuple[int, int, int, int]], None]): Called with the +1 delta of the chosen stat.
            bot_driver (BotDriver | None): The bot that chooses the reward, None if the player chooses it.
            on_chosen (Callable[[], object]): Called once the reward is chosen (the game screen
                closes the popup).
        """
        self.current_hp = current_hp
        self.max_hp = max_hp
        self._base_stats = base_stats
        self._on_heal = on_heal
        self._on_upgrade_stat = on_upgrade_stat
        self._bot_driver = bot_driver
        self.on_chosen = on_chosen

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
        for index, (stat_key, value) in enumerate(self._base_stats):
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
                    value=value,
                    delta=delta,
                    available=available,
                )
            )
        return tuple(options)

    def choose_heal(self) -> None:
        """Apply the heal reward, then close the popup."""
        self._on_heal()
        self.on_chosen()

    def choose_stat(self, stat_index: int) -> None:
        """
        Apply the +1 stat upgrade for the selected stat index.

        Args:
            stat_index (int): The index of the stat in stat_options.
        """
        option = self.stat_options[stat_index]
        self._on_upgrade_stat(option.delta)
        self.on_chosen()

    @property
    def is_bot_choice(self) -> bool:
        """Whether the bot chooses the reward: the buttons are not for the player."""
        return self._bot_driver is not None

    @property
    def bot_delay_ms(self) -> int:
        """Delay represented by the next bot timer event."""
        return 0 if self._bot_driver is None else self._bot_driver.speed.delay_ms

    def on_bot_step(self) -> bool:
        """
        Let the bot choose at the tick of its timer (each tick stands for the delay of its speed).

        Returns:
            bool: True if the reward is chosen (the popup closes).
        """
        return self.update_bot(self.bot_delay_ms)

    def update_bot(self, dt_ms: int) -> bool:
        """
        Let the bot choose the reward once its delay is over: the heal, or the stat it chose.

        Args:
            dt_ms (int): The time since the last update, in milliseconds.

        Returns:
            bool: True if the reward is chosen (the popup closes).
        """
        if self._bot_driver is None:
            return False
        step = self._bot_driver.update(dt_ms)
        if step is None or step.kind is not BotStepKind.REWARD:
            return False
        action = step.action
        if isinstance(action, RewardStatAction):
            delta = (action.move, action.attack, action.defense, action.range)
            option = next((option for option in self.stat_options if option.delta == delta), None)
            if option is not None and option.available:
                self.choose_stat(option.index)
                return True
        if self.can_heal or not self.can_choose_stat:
            self.choose_heal()
            return True
        return False
