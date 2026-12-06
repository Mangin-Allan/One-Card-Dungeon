import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Iterator

import pygame
import pytest
from pygame.event import Event
from pygame.rect import Rect

from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Observable
from ocd_app.ui.RootNode import RootNode
from ocd_app.ui.Spacer import Spacer

SCREEN = Rect(0, 0, 400, 300)


@pytest.fixture(autouse=True)
def pygame_started() -> Iterator[None]:
    pygame.init()
    yield
    pygame.quit()


def mount(content: Node) -> RootNode:
    root = RootNode(content)
    root.arrange(SCREEN)
    root.take_dirty()  # the first drawing is not under test
    return root


def motion(position: tuple[int, int]) -> Event:
    return Event(pygame.MOUSEMOTION, pos=position, rel=(0, 0), buttons=(0, 0, 0))


def click(position: tuple[int, int]) -> Event:
    return Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1)


class Probe(Node):
    """An interactive node that records the events it receives."""

    interactive = True

    def __init__(self, *, consume: bool = True, **kwargs: int) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.consume = consume
        self.events: list[int] = []
        self.ticks = 0

    def handle_event(self, event: Event) -> bool:
        self.events.append(event.type)
        return self.consume

    def update(self, dt_ms: int) -> None:
        self.ticks += dt_ms


# --- Layout -------------------------------------------------------------------------------


def test_a_column_shares_the_free_height_between_the_children_without_height() -> None:
    fixed, filler, centered = Node(height=50), Node(), Node(width=100, height=20)
    mount(Column(padding=Insets.all(10), gap=5, children=[fixed, filler, centered]))

    assert fixed.rect == Rect(10, 10, 380, 50)
    assert filler.rect == Rect(10, 65, 380, 300 - 20 - 50 - 20 - 10)
    assert centered.rect == Rect(150, 270, 100, 20)


def test_a_hidden_child_gives_its_space_and_only_its_column_is_redrawn() -> None:
    first, second = Node(height=40), Node(height=40)
    column = Column(height=100, children=[first, second])
    root = mount(Column(children=[column, Spacer()]))

    first.visible = False
    dirty = root.take_dirty()

    assert second.rect.top == 0
    assert all(column.rect.contains(rect) for rect in dirty)


def test_align_keeps_the_size_of_its_child_at_the_anchor() -> None:
    child = Node(width=40, height=20)
    mount(Align(child, anchor="bottom-right", margin=Insets.all(8)))

    assert child.rect == Rect(400 - 8 - 40, 300 - 8 - 20, 40, 20)


# --- Invalidation and bindings ------------------------------------------------------------


def test_a_bound_label_redraws_only_itself_when_its_value_changes() -> None:
    text = Observable("one")
    label = Label(Theme(), text, size=16, color=(255, 255, 255), height=30)
    root = mount(Column(children=[label, Spacer()]))

    text.value = "two"

    dirty = root.take_dirty()
    assert dirty and all(label.bounds().contains(rect) for rect in dirty)
    assert root.take_dirty() == []  # given once


def test_nothing_is_dirty_while_nothing_changes() -> None:
    text = Observable("same")
    root = mount(Label(Theme(), text, size=16, color=(0, 0, 0)))

    text.value = "same"
    root.update(16)

    assert root.take_dirty() == []


def test_disposing_the_tree_cancels_its_bindings() -> None:
    text = Observable("one")
    root = mount(Label(Theme(), text, size=16, color=(0, 0, 0)))
    assert text.subscriber_count == 1

    root.dispose()

    assert text.subscriber_count == 0


# --- Events -------------------------------------------------------------------------------


def test_a_click_goes_to_the_topmost_node_and_bubbles_up_until_consumed() -> None:
    parent = Probe()
    under, over = Probe(), Probe(consume=False)
    parent.add(under)
    parent.add(over)
    root = mount(parent)

    root.dispatch_event(click((10, 10)))

    assert over.events == [pygame.MOUSEBUTTONDOWN]
    assert under.events == []  # a sibling is not a parent
    assert parent.events == [pygame.MOUSEBUTTONDOWN]


def test_the_root_tells_a_button_when_the_mouse_enters_and_leaves_it() -> None:
    button = ButtonNode(Theme(), "Go", lambda: None, width=100)
    root = mount(Align(button))

    root.dispatch_event(motion(button.rect.center))
    entered = root.take_dirty()
    root.dispatch_event(motion((button.rect.centerx + 1, button.rect.centery)))
    moved_inside = root.take_dirty()
    root.dispatch_event(motion((0, 0)))

    assert entered == [button.rect]
    assert moved_inside == []
    assert not button.hovered


def test_a_disabled_button_consumes_the_click_without_acting() -> None:
    enabled = Observable(False)
    clicks: list[str] = []
    button = ButtonNode(Theme(), "Go", lambda: clicks.append("go"), enabled=enabled, width=100)
    root = mount(Align(button))

    root.dispatch_event(click(button.rect.center))
    enabled.value = True
    root.dispatch_event(click(button.rect.center))

    assert clicks == ["go"]


def test_a_captured_node_receives_the_mouse_events_anywhere() -> None:
    dragged = Probe(width=10, height=10)
    other = Probe()
    root = mount(Node(children=[other, Align(dragged, anchor="top-left")]))

    root.capture(dragged)
    root.dispatch_event(motion((300, 200)))
    root.capture(None)
    root.dispatch_event(click((300, 200)))

    assert dragged.events == [pygame.MOUSEMOTION]
    assert other.events == [pygame.MOUSEBUTTONDOWN]


def test_a_shortcut_runs_its_action_on_its_key() -> None:
    calls: list[str] = []
    root = mount(Node(children=[Shortcut(pygame.K_ESCAPE, lambda: calls.append("esc"))]))

    root.dispatch_event(Event(pygame.KEYDOWN, key=pygame.K_a))
    root.dispatch_event(Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))

    assert calls == ["esc"]


def test_only_the_animated_nodes_are_updated() -> None:
    still, moving = Probe(), Probe()
    moving.animated = True
    root = mount(Node(children=[still, moving]))

    root.update(16)
    moving.animated = False
    root.update(16)

    assert (still.ticks, moving.ticks) == (0, 16)
