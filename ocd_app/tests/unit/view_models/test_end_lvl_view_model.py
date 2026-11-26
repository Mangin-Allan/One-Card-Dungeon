"""Tests of the rewards of the end of level."""

from unittest.mock import Mock

from ocd_app.view_models.EndLvlViewModel import EndLvlViewModel

_STATS = (("move", 1, "move"), ("attack", 1, "attack"), ("defense", 1, "defense"), ("range", 1, "range"))


def test_a_living_player_chooses_any_reward() -> None:
    vm = EndLvlViewModel(3, 6, _STATS, Mock(), Mock())

    assert vm.can_heal is True
    assert vm.can_choose_stat is True


def test_a_dead_player_can_only_heal_to_come_back() -> None:
    vm = EndLvlViewModel(0, 6, _STATS, Mock(), Mock())

    assert vm.can_heal is True
    assert vm.can_choose_stat is False
    assert "heal" in vm.subtitle.lower()
