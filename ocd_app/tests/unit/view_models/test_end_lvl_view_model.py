"""Tests of the rewards of the end of level."""

from unittest.mock import Mock

from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction

_STATS = (("move", 1), ("attack", 1), ("defense", 1), ("range", 1))


def test_a_living_player_chooses_any_reward() -> None:
    vm = EndLvlViewModel(3, 6, _STATS, Mock(), Mock())

    assert vm.can_heal is True
    assert vm.can_choose_stat is True


def test_a_dead_player_can_only_heal_to_come_back() -> None:
    vm = EndLvlViewModel(0, 6, _STATS, Mock(), Mock())

    assert vm.can_heal is True
    assert vm.can_choose_stat is False


def test_a_base_stat_at_6_can_not_be_chosen() -> None:
    stats = (("move", 1), ("attack", 6), ("defense", 5), ("range", 2))
    vm = EndLvlViewModel(3, 6, stats, Mock(), Mock())

    assert [option.available for option in vm.stat_options] == [True, False, True, True]
    assert vm.stat_options[1].key == "attack"


def bot_choosing(step: BotStep | None) -> Mock:
    driver = Mock(spec=BotDriver)
    driver.update.return_value = step
    return driver


def test_the_bot_upgrades_the_stat_it_chose() -> None:
    on_upgrade = Mock()
    driver = bot_choosing(BotStep(BotStepKind.REWARD, RewardStatAction(0, defense=1)))
    vm = EndLvlViewModel(3, 6, _STATS, Mock(), on_upgrade, bot_driver=driver)

    assert vm.is_bot_choice is True
    assert vm.update_bot(700) is True
    on_upgrade.assert_called_once_with((0, 0, 1, 0))


def test_the_bot_heals_when_it_chose_the_heal() -> None:
    on_heal = Mock()
    vm = EndLvlViewModel(3, 6, _STATS, on_heal, Mock(), bot_driver=bot_choosing(BotStep(BotStepKind.REWARD, RewardHpAction(0))))

    assert vm.update_bot(700) is True
    on_heal.assert_called_once()


def test_nothing_is_chosen_before_the_delay_of_the_bot() -> None:
    on_heal, on_upgrade = Mock(), Mock()
    vm = EndLvlViewModel(3, 6, _STATS, on_heal, on_upgrade, bot_driver=bot_choosing(None))

    assert vm.update_bot(10) is False
    on_heal.assert_not_called()
    on_upgrade.assert_not_called()


def test_the_player_chooses_when_there_is_no_bot() -> None:
    vm = EndLvlViewModel(3, 6, _STATS, Mock(), Mock())

    assert vm.is_bot_choice is False
    assert vm.update_bot(10_000) is False



def test_a_chosen_reward_closes_the_popup() -> None:
    on_chosen = Mock()
    heal = EndLvlViewModel(3, 6, _STATS, Mock(), Mock(), on_chosen=on_chosen)
    stat = EndLvlViewModel(3, 6, _STATS, Mock(), Mock(), on_chosen=on_chosen)

    heal.choose_heal()
    stat.choose_stat(2)

    assert on_chosen.call_count == 2


def test_the_reward_of_the_bot_closes_the_popup_at_the_tick_of_its_timer() -> None:
    on_chosen = Mock()
    driver = bot_choosing(BotStep(BotStepKind.REWARD, RewardHpAction(0)))
    driver.speed = Mock(delay_ms=700)
    vm = EndLvlViewModel(3, 6, _STATS, Mock(), Mock(), bot_driver=driver, on_chosen=on_chosen)

    assert vm.on_bot_step() is True
    driver.update.assert_called_once_with(700)
    on_chosen.assert_called_once_with()
