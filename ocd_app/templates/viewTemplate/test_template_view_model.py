"""TEMPLATE - the view model is tested without pygame: plain state in, plain state out."""

from TemplateViewModel import TemplateAction, TemplateViewModel


def test_value_stays_within_bounds() -> None:
    view_model = TemplateViewModel(value=TemplateViewModel.MAX_VALUE)
    assert not view_model.change_value(1)
    assert view_model.value == TemplateViewModel.MAX_VALUE
    assert not view_model.can_increase


def test_change_value_tells_when_it_changed() -> None:
    view_model = TemplateViewModel(value=5)
    assert view_model.change_value(-1)
    assert view_model.value_label == "4 / 10"


def test_toggle_option_changes_the_label() -> None:
    view_model = TemplateViewModel()
    view_model.toggle_option()
    assert view_model.option_label == "Option: ON"


def test_back_asks_to_leave() -> None:
    assert TemplateViewModel().back() is TemplateAction.BACK
