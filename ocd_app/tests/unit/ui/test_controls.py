"""The layouts and controls of the composed views."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from collections.abc import Callable, Iterator

import pygame
import pytest
from ocd_app.services.Themes import Theme
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Dynamic import Dynamic
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.ListBox import ListBox
from ocd_app.ui.controls.Loading import Loading
from ocd_app.ui.controls.Modal import Modal
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Paragraph import Paragraph
from ocd_app.ui.controls.PopupHost import PopupHost
from ocd_app.ui.controls.ScrollBar import ScrollBar
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.controls.TextField import TextField
from ocd_app.ui.controls.TextRow import TextRow
from ocd_app.ui.controls.Ticker import Ticker
from ocd_app.ui.controls.Veil import Veil
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Observable
from ocd_app.ui.RootNode import RootNode
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.views.PopupView import PopupView
from pygame.event import Event
from pygame.rect import Rect

SCREEN = Rect(0, 0, 400, 300)


@pytest.fixture(autouse=True)
def pygame_started() -> Iterator[None]:
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def theme() -> Theme:
    return Theme()


def mount(content: Node) -> RootNode:
    root = RootNode(content)
    root.arrange(SCREEN)
    root.take_dirty()  # the first drawing is not under test
    return root


def motion(position: tuple[int, int]) -> Event:
    return Event(pygame.MOUSEMOTION, pos=position, rel=(0, 0), buttons=(0, 0, 0))


def click(position: tuple[int, int]) -> Event:
    return Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1)


def keydown(key_code: int) -> Event:
    return Event(pygame.KEYDOWN, key=key_code, mod=0, unicode="", scancode=0)


def wheel(y: int) -> Event:
    return Event(pygame.MOUSEWHEEL, x=0, y=y)  # no position: it goes where the mouse was seen last


def release(position: tuple[int, int]) -> Event:
    return Event(pygame.MOUSEBUTTONUP, pos=position, button=1)


class Drawn(Node):
    """A node that draws something (a square), unlike the containers."""

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (255, 0, 0), self.rect)


# --- Layouts -----------------------------------------------------------------------


def test_a_row_shares_the_free_width_and_centers_the_children_vertically() -> None:
    fixed, filler, small = Node(width=50), Node(), Node(width=20, height=10)
    mount(Row(padding=Insets.all(10), gap=5, children=[fixed, filler, small]))

    assert fixed.rect == Rect(10, 10, 50, 280)
    assert filler.rect == Rect(65, 10, 400 - 20 - 50 - 20 - 10, 280)
    assert small.rect == Rect(370, 145, 20, 10)


def test_a_child_is_never_wider_than_its_container() -> None:
    in_align, in_column = Node(width=560, height=20), Node(width=560, height=20)
    mount(Node(children=[Align(in_align, margin=Insets.all(32)), Column(children=[in_column])]))

    assert in_align.rect.width == 400 - 64
    assert in_column.rect.width == 400


def test_the_fillers_of_a_column_stop_at_their_greatest_height() -> None:
    buttons = [Node(), Node()]
    mount(Column(gap=10, max_fill_height=52, children=buttons))

    assert [button.rect.height for button in buttons] == [52, 52]
    assert buttons[1].rect.top == 62


def test_a_bound_visibility_hides_the_node_and_gives_its_space() -> None:
    shown = Observable(True)
    first, second = Node(height=40, visible=shown), Node(height=40)
    root = mount(Column(children=[first, second]))

    shown.value = False
    root.take_dirty()

    assert not first.visible
    assert second.rect.top == 0


def test_hiding_a_container_redraws_what_its_children_draw_not_its_whole_rectangle() -> None:
    shown = Observable(True)
    square = Drawn(width=20, height=20)
    root = mount(Node(visible=shown, children=[Align(square)]))

    shown.value = False

    assert root.take_dirty() == [square.rect]


# --- Label, button, panel -------------------------------------------------------------


def ink(root: RootNode) -> Rect:
    """Where the tree draws something, on a transparent screen."""
    surface = pygame.Surface(SCREEN.size, pygame.SRCALPHA)
    root.render(surface)
    return surface.get_bounding_rect()


def test_a_label_can_stand_against_an_edge(theme: Theme) -> None:
    left = ink(mount(Label(theme, "Hi", size=16, color=(255, 255, 255), align="left")))
    right = ink(mount(Label(theme, "Hi", size=16, color=(255, 255, 255), align="right")))

    assert left.left < 4
    assert right.right > 396


def test_a_long_text_is_cut_at_the_edges_of_its_label(theme: Theme) -> None:
    text = Observable("A VERY LONG TEXT FOR SUCH A LABEL")
    label = Label(theme, text, size=16, color=(255, 255, 255), width=40, height=8)
    root = mount(Align(label))

    drawn = ink(root)
    assert drawn and label.rect.contains(drawn)

    text.value = "AN EVEN LONGER TEXT FOR SUCH A SMALL LABEL"
    assert root.take_dirty() == [label.rect]


def test_a_button_follows_its_selection(theme: Theme) -> None:
    chosen = Observable("fr")
    french = ButtonNode(theme, "FR", lambda: None, selected=chosen.map(lambda language: language == "fr"))
    root = mount(Align(french, anchor="top"))

    chosen.value = "en"

    assert not french.selected
    assert root.take_dirty() == [french.rect]


def test_a_disabled_button_still_shows_that_it_is_selected(theme: Theme) -> None:
    def background(button: ButtonNode) -> tuple[int, int, int]:
        mount(Align(button, anchor="top"))
        surface = pygame.Surface(SCREEN.size)
        button.draw(surface)
        return surface.get_at((button.rect.left + 5, button.rect.top + 5))[:3]

    greyed = background(ButtonNode(theme, "Go", lambda: None, enabled=False, width=100))
    selected = background(ButtonNode(theme, "Go", lambda: None, enabled=False, selected=True, width=100))

    assert selected != greyed
    assert selected == background(ButtonNode(theme, "Go", lambda: None, primary=True, width=100))


def test_a_long_label_is_cut_at_the_border_of_its_button(theme: Theme) -> None:
    enabled = Observable(True)
    button = ButtonNode(theme, "A VERY LONG TRANSLATION", lambda: None, enabled=enabled, width=40)
    root = mount(Align(button, anchor="top"))
    background = (1, 2, 3)
    surface = pygame.Surface(SCREEN.size)
    surface.fill(background)

    root.render(surface)
    enabled.value = False

    assert root.take_dirty() == [button.rect]
    assert surface.get_at((button.rect.left - 1, button.rect.centery))[:3] == background
    assert surface.get_at((button.rect.right, button.rect.centery))[:3] == background
    assert surface.get_at((button.rect.left, button.rect.centery))[:3] == theme.GRIS_BORD


def test_a_panel_follows_its_border(theme: Theme) -> None:
    border = Observable(theme.GRIS_BORD)
    panel = Panel(theme, border=border, width=100, height=40)
    root = mount(Align(panel))

    border.value = theme.CUIVRE_CLAIR

    assert panel.border == theme.CUIVRE_CLAIR
    assert root.take_dirty() == [panel.rect]


def test_a_shortcut_can_have_several_keys() -> None:
    calls: list[str] = []
    root = mount(Node(children=[Shortcut((pygame.K_RETURN, pygame.K_KP_ENTER), lambda: calls.append("go"))]))

    root.dispatch_event(keydown(pygame.K_KP_ENTER))
    root.dispatch_event(keydown(pygame.K_RETURN))

    assert calls == ["go", "go"]


# --- Text ----------------------------------------------------------------------------


def test_only_the_focused_field_receives_the_typed_text(theme: Theme) -> None:
    focused = Observable("first")
    texts = {"first": Observable(""), "second": Observable("")}

    def field(name: str) -> TextField:
        return TextField(
            theme,
            texts[name],
            focused=focused.map(lambda current: current == name),
            on_focus=lambda: setattr(focused, "value", name),
            on_type=lambda text: setattr(texts[name], "value", texts[name].value + text),
            on_erase=lambda: setattr(texts[name], "value", texts[name].value[:-1]),
            height=40,
        )

    first, second = field("first"), field("second")
    root = mount(Column(children=[first, second]))

    root.dispatch_event(Event(pygame.TEXTINPUT, text="ab"))
    root.dispatch_event(click(second.rect.center))
    root.dispatch_event(Event(pygame.TEXTINPUT, text="cd"))
    root.dispatch_event(keydown(pygame.K_BACKSPACE))

    assert (texts["first"].value, texts["second"].value) == ("ab", "c")
    assert second.text == "c" and second.focused and not first.focused


def test_an_empty_field_shows_its_placeholder(theme: Theme) -> None:
    text = Observable("")
    field = TextField(theme, text, focused=False, placeholder="PASSWORD", height=40)
    root = mount(Column(children=[field]))

    text.value = "***"

    assert root.take_dirty() == [field.rect]
    assert field.text == "***"


def test_a_paragraph_wraps_its_text_to_its_width(theme: Theme) -> None:
    paragraph = Paragraph(theme, "A" * 60, size=16, color=(0, 0, 0), width=100, height=100)
    mount(Align(paragraph))

    font = theme.get_font(16)
    assert len(paragraph.lines) > 1
    assert "".join(paragraph.lines) == "A" * 60
    assert all(font.size(line)[0] <= 100 for line in paragraph.lines)


# --- List box ------------------------------------------------------------------------


def text_rows(theme: Theme, count: int, on_click: Callable[[int], object] | None = None) -> tuple[Node, ...]:
    """Rows of text, each telling its index when it is clicked."""
    return tuple(
        TextRow(theme, f"line {index}", on_click=None if on_click is None else lambda index=index: on_click(index))
        for index in range(count)
    )


def test_the_wheel_scrolls_the_list_under_the_mouse(theme: Theme) -> None:
    selected: list[int] = []
    list_box = ListBox(text_rows(theme, 20, selected.append), row_height=40, padding=0)
    other = ListBox(text_rows(theme, 20), row_height=40, padding=0)
    root = mount(Row(children=[list_box, other]))

    root.dispatch_event(motion(list_box.rect.center))
    root.dispatch_event(wheel(-2))
    root.dispatch_event(click(list_box.items[2].rect.center))

    assert (list_box.scroll, other.scroll) == (2, 0)
    assert selected == [2]


def test_a_list_with_a_number_of_rows_shrinks_them_to_fit(theme: Theme) -> None:
    list_box = ListBox(text_rows(theme, 6), rows=3, row_height=100, gap=10, padding=0)
    mount(Align(list_box, anchor="top"))  # the screen is shorter than 3 rows of 100

    height = list_box.shown_row_height
    assert height == (list_box.rect.height - 2 * 10) // 3
    assert [row.visible for row in list_box.items] == [True] * 3 + [False] * 3
    assert list_box.items[1].rect.top == list_box.items[0].rect.bottom + 10

    list_box.scroll_by(5)

    assert [row.visible for row in list_box.items] == [False] * 3 + [True] * 3


def test_the_scroll_stays_within_a_shorter_list(theme: Theme) -> None:
    items = Observable(text_rows(theme, 20))
    list_box = ListBox(items, row_height=30, padding=0)
    mount(list_box)
    list_box.scroll_by(100)
    assert list_box.scroll == 20 - 10

    items.value = items.value[:12]

    assert list_box.scroll == 2


def test_a_wheel_with_a_position_scrolls_the_list_at_that_position(theme: Theme) -> None:
    first = ListBox(text_rows(theme, 20), row_height=40, padding=0)
    second = ListBox(text_rows(theme, 20), row_height=40, padding=0)
    root = mount(Row(children=[first, second]))
    root.dispatch_event(motion(first.rect.center))

    root.dispatch_event(Event(pygame.MOUSEWHEEL, x=0, y=-1, pos=second.rect.center))

    assert (first.scroll, second.scroll) == (0, 1)


def scrolled_list(theme: Theme, count: int) -> tuple[RootNode, ListBox, ScrollBar]:
    """A list of 30 pixels high lines (10 fit on the screen) and its scroll bar."""
    list_box = ListBox(text_rows(theme, count), row_height=30, padding=0)
    bar = ScrollBar(theme, list_box, width=10)
    root = mount(Row(gap=12, children=[list_box, bar]))
    return root, list_box, bar


def test_the_thumb_of_a_scroll_bar_shows_the_part_of_the_list_seen(theme: Theme) -> None:
    root, list_box, bar = scrolled_list(theme, 40)

    assert bar.thumb_rect() == Rect(bar.rect.left, 0, 10, 75)  # 10 lines of 40 on 300 pixels

    list_box.scroll_to(15)
    assert bar.thumb_rect().top == (300 - 75) // 2
    assert bar.rect in root.take_dirty()

    list_box.scroll_by(100)
    assert bar.thumb_rect().bottom == bar.rect.bottom


def test_a_click_on_the_track_brings_the_thumb_and_drags_it(theme: Theme) -> None:
    root, list_box, bar = scrolled_list(theme, 40)

    root.dispatch_event(click((bar.rect.centerx, bar.rect.bottom - 1)))
    assert list_box.scroll == 30

    root.dispatch_event(motion((0, 0)))  # out of the bar: the drag goes on
    assert list_box.scroll == 0
    assert bar.dragging

    root.dispatch_event(release((0, 0)))
    root.dispatch_event(motion((bar.rect.centerx, bar.rect.bottom - 1)))
    assert list_box.scroll == 0
    assert not bar.dragging


def test_the_thumb_keeps_the_point_where_it_was_grabbed(theme: Theme) -> None:
    root, list_box, bar = scrolled_list(theme, 40)

    root.dispatch_event(click((bar.rect.centerx, 60)))  # on the thumb, near its bottom
    assert list_box.scroll == 0

    root.dispatch_event(motion((bar.rect.centerx, 60 + 225 // 2)))  # half of its travel
    assert list_box.scroll == 15


def test_the_wheel_over_the_scroll_bar_scrolls_its_list(theme: Theme) -> None:
    root, list_box, bar = scrolled_list(theme, 40)

    root.dispatch_event(motion(bar.rect.center))
    root.dispatch_event(wheel(-2))

    assert list_box.scroll == 2


def test_a_scroll_bar_is_not_drawn_nor_used_while_the_list_fits(theme: Theme) -> None:
    root, list_box, bar = scrolled_list(theme, 5)
    surface = pygame.Surface(SCREEN.size)
    surface.fill((1, 2, 3))

    root.render(surface)
    root.dispatch_event(click(bar.rect.center))

    assert not bar.scrollable
    assert surface.get_at(bar.rect.center)[:3] == (1, 2, 3)
    assert not bar.dragging
    assert list_box.scroll == 0


# --- Loading, modal, dynamic, ticker -------------------------------------------------------


def test_the_loading_veil_blocks_the_screen_while_shown(theme: Theme) -> None:
    sending = Observable(False)
    clicks: list[str] = []
    keys: list[str] = []
    button = ButtonNode(theme, "Go", lambda: clicks.append("go"), width=100)
    loading = Loading(theme, "Wait", visible=sending)
    root = mount(Node(children=[Align(button), Shortcut(pygame.K_a, lambda: keys.append("a")), loading]))

    sending.value = True
    root.dispatch_event(click(button.rect.center))
    root.dispatch_event(keydown(pygame.K_a))
    sending.value = False
    root.dispatch_event(click(button.rect.center))

    assert clicks == ["go"]
    assert keys == []


def test_the_loading_dots_redraw_only_their_label(theme: Theme) -> None:
    loading = Loading(theme, "Wait", visible=True)
    root = mount(loading)

    root.update(Loading.DOT_MS - 1)
    assert root.take_dirty() == []
    root.update(1)

    assert root.take_dirty() == [loading.label.rect]
    assert loading.text == "Wait."


def test_a_modal_layer_keeps_the_screen_under_it_from_reacting(theme: Theme) -> None:
    clicks: list[str] = []
    under = ButtonNode(theme, "Under", lambda: clicks.append("under"), width=100)
    popup_button = ButtonNode(theme, "Popup", lambda: clicks.append("popup"), width=100)
    root = mount(Node(children=[
        Align(under, anchor="top"),
        Shortcut(pygame.K_ESCAPE, lambda: clicks.append("escape")),
        Modal(Align(popup_button, anchor="bottom")),
    ]))

    root.dispatch_event(click(under.rect.center))
    root.dispatch_event(keydown(pygame.K_ESCAPE))
    root.dispatch_event(click(popup_button.rect.center))

    assert clicks == ["popup"]


def test_a_dynamic_content_is_built_again_and_the_old_one_released(theme: Theme) -> None:
    popup: Observable[str | None] = Observable(None)
    text = Observable("hello")
    built: list[Label] = []

    def build(title: str | None) -> Node | None:
        if title is None:
            return None
        label = Label(theme, text, size=16, color=(0, 0, 0), width=100, height=20)
        built.append(label)
        return Align(label)

    dynamic = Dynamic(popup, build)
    root = mount(Node(children=[dynamic]))
    assert dynamic.content is None

    popup.value = "first"
    assert built[0].rect.center == SCREEN.center
    assert root.take_dirty() == [built[0].bounds()]  # the new content, not the whole screen
    assert text.subscriber_count == 1

    popup.value = None
    assert dynamic.content is None
    assert text.subscriber_count == 0  # the old content is disposed
    assert built[0].root is None


class ClickViewModel:
    """The view model of a popup: a title, a button that counts its clicks, and tasks."""

    def __init__(self) -> None:
        self.title = Observable("Popup")
        self.clicks = 0
        self.tasks = Tasks()

    def click(self) -> None:
        self.clicks += 1


class ClickPopup(PopupView[ClickViewModel]):
    """A popup of 200x100: its title and its button."""

    def compose(self) -> Node:
        self.button = ButtonNode(self.theme, "OK", self.view_model.click, width=100)
        return Panel(self.theme, blocks_mouse=True, width=200, height=100, children=[
            Column(children=[
                Label(self.theme, self.view_model.title, size=16, color=(0, 0, 0), height=20),
                self.button,
            ]),
        ])


def test_a_popup_view_is_centered_over_a_modal_layer(theme: Theme) -> None:
    clicks: list[str] = []
    under = ButtonNode(theme, "Under", lambda: clicks.append("under"), width=100)
    popup = ClickPopup(theme, ClickViewModel())
    root = mount(Node(children=[
        Align(under, anchor="top"),
        Shortcut(pygame.K_ESCAPE, lambda: clicks.append("escape")),
        PopupHost(popup),
    ]))

    assert popup.content.rect.size == (200, 100)
    assert popup.content.rect.center == SCREEN.center
    root.dispatch_event(click(under.rect.center))
    root.dispatch_event(keydown(pygame.K_ESCAPE))
    root.dispatch_event(click(popup.button.rect.center))

    assert clicks == []
    assert popup.view_model.clicks == 1


def test_a_veiled_popup_view_darkens_the_screen_under_it(theme: Theme) -> None:
    shown = Observable(False)
    popup = ClickPopup(theme, ClickViewModel())
    root = mount(Node(children=[Dynamic(shown, lambda show: PopupHost(popup, veil=True) if show else None)]))

    shown.value = True

    assert [node.rect for node in root.walk() if isinstance(node, Veil)] == [SCREEN]
    assert SCREEN in root.take_dirty()  # the whole screen is darkened
    assert popup.content.rect.center == SCREEN.center
    root.dispatch_event(click(popup.button.rect.center))
    assert popup.view_model.clicks == 1


def test_a_popup_view_is_released_when_it_leaves_the_tree(theme: Theme) -> None:
    shown = Observable(False)
    view_models: list[ClickViewModel] = []

    def build(show: bool) -> Node | None:
        if not show:
            return None
        view_models.append(ClickViewModel())
        return PopupHost(ClickPopup(theme, view_models[-1]))

    root = mount(Node(children=[Dynamic(shown, build)]))
    shown.value = True
    assert view_models[0].title.subscriber_count == 1

    shown.value = False  # the popup closes, the screen stays
    assert view_models[0].title.subscriber_count == 0
    assert view_models[0].tasks.cancelled

    shown.value = True
    root.dispose()  # the screen goes away with its popup
    assert view_models[1].title.subscriber_count == 0
    assert view_models[1].tasks.cancelled


def test_the_hover_moves_to_a_content_that_appears_under_the_mouse(theme: Theme) -> None:
    shown: Observable[bool] = Observable(False)
    under = ButtonNode(theme, "Under", lambda: None, width=100)
    over = ButtonNode(theme, "Over", lambda: None, width=100)
    root = mount(Node(children=[
        Align(under),
        Dynamic(shown, lambda show: Align(over) if show else None),
    ]))
    root.dispatch_event(motion(under.rect.center))
    assert under.hovered

    shown.value = True
    root.take_dirty()

    assert over.hovered and not under.hovered


def test_a_ticker_is_called_at_each_frame() -> None:
    ticks: list[int] = []
    root = mount(Node(children=[Ticker(ticks.append)]))

    root.update(16)
    root.update(17)

    assert ticks == [16, 17]


def test_a_disposed_tree_stops_its_animations_during_the_frame() -> None:
    calls: list[str] = []
    root_holder: list[RootNode] = []

    def leave(_dt_ms: int) -> None:
        calls.append("leave")
        root_holder[0].dispose()  # the view is replaced by another one during the frame

    root = mount(Node(children=[Ticker(leave), Ticker(lambda _dt_ms: calls.append("late"))]))
    root_holder.append(root)

    root.update(16)

    assert calls == ["leave"]


def test_a_spacer_can_follow_a_visibility(theme: Theme) -> None:
    shown = Observable(False)
    spacer = Spacer(visible=shown)
    mount(Row(children=[Node(), spacer]))

    shown.value = True

    assert spacer.visible
