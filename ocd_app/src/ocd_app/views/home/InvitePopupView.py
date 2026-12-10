"""The popup shown to a player invited in a party: accept or decline."""

from __future__ import annotations

from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Paragraph import Paragraph
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Row import Row
from ocd_app.view_models.InvitePopupViewModel import InvitePopupViewModel
from ocd_app.views.PopupView import PopupView


class InvitePopupView(PopupView[InvitePopupViewModel]):
    """
    The invite received from another player: who invites, and two buttons to answer.

    Attributes:
        WIDTH, HEIGHT (int): The size of the popup.
        sender_text (Paragraph): Who invites (a long pseudo is wrapped).
        accept_button, decline_button (ButtonNode): The answers.
    """

    WIDTH: int = 380
    HEIGHT: int = 220

    def compose(self) -> Node:
        """The title, who invites, and the two answers."""
        theme, vm = self.theme, self.view_model
        text, grid = InternationalisationService.getInstance().getValue, theme.GRID
        self.sender_text = Paragraph(
            theme,
            f"{vm.invite.sender.upper()} {text('invite_invite_you')}",
            size=2 * grid,
            color=theme.OS_CLAIR,
            width=self.WIDTH - 8 * grid,
        )
        self.accept_button = ButtonNode(theme, text("invite_accept"), vm.accept, primary=True)
        self.decline_button = ButtonNode(theme, text("invite_decline"), vm.decline)
        return Panel(
            theme,
            fill=theme.FER_NOIR,
            border=theme.CUIVRE_CLAIR,
            decorative_corners=True,
            blocks_mouse=True,
            width=self.WIDTH,
            height=self.HEIGHT,
            children=[
                Column(padding=Insets.all(2 * grid), children=[
                    Label(theme, text("invite_party_invite"), size=3 * grid, color=theme.CUIVRE_TEXTE, height=4 * grid),
                    self.sender_text,
                    Row(height=theme.BUTTON_HEIGHT, gap=2 * grid, children=[self.accept_button, self.decline_button]),
                ]),
            ],
        )
