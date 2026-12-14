"""A wrapped, scrollable body of rules tutorial text."""

from ocd_app.services.Themes import Theme
from ocd_app.ui.controls.ListBox import ListBox
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.ScrollBar import ScrollBar
from ocd_app.ui.controls.TextRow import TextRow
from ocd_app.ui.Node import Node
from ocd_app.ui.Row import Row


class TutorialBody(Node):
    """A wrapped, scrollable tutorial text that reflows when its panel is resized."""

    SCROLLBAR_WIDTH: int = 8
    SCROLLBAR_GAP: int = 8
    TEXT_INSETS: int = 32

    def __init__(self, theme: Theme, text: str) -> None:
        self.theme = theme
        self.text = text
        self.font = theme.get_font(theme.GRID * 2)
        self.list_box = ListBox((), row_height=self.font.get_linesize() + 4)
        self.scroll_bar = ScrollBar(theme, self.list_box, width=self.SCROLLBAR_WIDTH)
        self.row = Row(
            gap=self.SCROLLBAR_GAP,
            children=[
                Panel(theme, fill=theme.BOIS_SOMBRE, border=theme.CUIVRE, children=[self.list_box]),
                self.scroll_bar,
            ],
        )
        super().__init__(children=[self.row])

    def on_arranged(self) -> None:
        text_width = max(
            1,
            self.rect.width - self.SCROLLBAR_WIDTH - self.SCROLLBAR_GAP - self.TEXT_INSETS,
        )
        lines: list[TextRow] = []
        for paragraph in self.text.splitlines():
            line = ""
            for word in paragraph.split():
                candidate = f"{line} {word}".strip()
                if line and self.font.size(candidate)[0] > text_width:
                    lines.append(TextRow(self.theme, line))
                    line = word
                else:
                    line = candidate
            if line:
                lines.append(TextRow(self.theme, line))
        self.list_box.set_items(tuple(lines))
