"""The profile popup of the main menu: invite a player by their pseudo, or leave the party."""

from __future__ import annotations

from typing import ClassVar

import pygame
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.LeaveError import LeaveError
from ocd_app.services.Themes import Color, Theme
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.Paragraph import Paragraph
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.controls.TextField import TextField
from ocd_app.ui.controls.Ticker import Ticker
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable, computed
from ocd_app.ui.Row import Row
from ocd_app.view_models.ProfilePopupViewModel import (
    InviteMessages,
    ProfilePopupViewModel,
    ProfileWaiting,
)
from ocd_app.views.PopupView import PopupView


class ProfilePopupView(PopupView[ProfilePopupViewModel]):
    """
    The profile popup. Alone, the player types a pseudo and invites them (Enter or the button);
    in a party, the partner is shown with a button to leave the party. Escape or X closes it.

    While the lobby answers, the action button is hidden and a waiting message is shown.

    Attributes:
        WIDTH, HEIGHT (int): The size of the popup alone.
        PARTY_EXTRA_HEIGHT (int): How much taller it is in a party (a long partner name).
        INVITE_MESSAGE_KEYS (dict[InviteMessages, str]): The translation key of each invite error.
        LEAVE_MESSAGE_KEYS (dict[LeaveError, str]): The translation key of each leave error.
        close_button (ButtonNode): Closes the popup.
        action_button (ButtonNode): Invites the typed pseudo, or leaves the party.
        query_field (TextField | None): Where the pseudo is typed (None in a party).
        partner_text (Paragraph | None): The partner (None alone).
        message (Label): The waiting or error message.
    """

    WIDTH: int = 400
    HEIGHT: int = 230
    PARTY_EXTRA_HEIGHT: int = 24
    INVITE_MESSAGE_KEYS: ClassVar[dict[InviteMessages, str]] = {
        InviteMessages.UNKNOWN_ERROR: "profile_internal_error",
        InviteMessages.INVITE_DECLINED: "profile_invite_declined",
        InviteMessages.PLAYER_OFFLINE: "profile_player_offline",
        InviteMessages.INVITE_TIMEOUT: "profile_invite_timeout",
        InviteMessages.CANNOT_INVITE_SELF: "profile_invite_self",
        InviteMessages.PARTY_FULL: "profile_party_full",
        InviteMessages.ENTER_PSEUDO: "profile_enter_pseudo",
    }
    LEAVE_MESSAGE_KEYS: ClassVar[dict[LeaveError, str]] = {
        LeaveError.CONNECTION_LOST: "profile_leave_connection_lost",
        LeaveError.NOT_IN_PARTY: "profile_leave_not_in_party",
        LeaveError.SERVER_NEEDS_UPDATE: "profile_leave_server_update",
        LeaveError.OTHER: "profile_leave_failed",
    }

    def __init__(self, theme: Theme, view_model: ProfilePopupViewModel) -> None:
        """
        Create the popup.

        Args:
            theme (Theme): The graphic charter.
            view_model (ProfilePopupViewModel): The state of the popup.
        """
        self.i18n = InternationalisationService.getInstance()
        self.query_field: TextField | None = None
        self.partner_text: Paragraph | None = None
        super().__init__(theme, view_model)

    def compose(self) -> Node:
        """The title and X, the pseudo field (or the partner), the action button and the message."""
        theme, vm = self.theme, self.view_model
        text, grid = self.i18n.getValue, theme.GRID
        extra = self.PARTY_EXTRA_HEIGHT if vm.in_party else 0
        idle = vm.waiting.map(lambda waiting: waiting is ProfileWaiting.NOTHING)

        self.close_button = ButtonNode(theme, "X", vm.close, width=4 * grid, height=4 * grid)
        middle: Node
        if vm.in_party:
            partner = text("profile_with_partner").format(partner=vm.session.partner)
            middle = self.partner_text = Paragraph(
                theme, partner, size=2 * grid, color=theme.OS_CLAIR, height=5 * grid + extra
            )
            self.action_button = ButtonNode(theme, text("profile_leave_group"), vm.leave_party, visible=idle)
        else:
            middle = self.query_field = TextField(
                theme,
                vm.query,
                focused=idle,
                on_type=vm.type_text,
                on_erase=vm.erase,
                on_submit=vm.invite,
                size=2 * grid,
                fill=theme.CHARBON,
                border=theme.CUIVRE,
                focused_border=theme.CUIVRE,
                padding=grid,
                height=5 * grid,
            )
            self.action_button = ButtonNode(
                theme, text("profile_invite_button"), vm.invite, primary=True, visible=idle
            )
        status = self._status()
        self.message = Label(
            theme, status.map(lambda pair: pair[0]), size=2 * grid, color=status.map(lambda pair: pair[1]), height=3 * grid
        )
        title = text("profile_group_title" if vm.in_party else "profile_title")
        return Panel(
            theme,
            fill=theme.FER_NOIR,
            border=theme.CUIVRE_CLAIR,
            decorative_corners=True,
            blocks_mouse=True,
            width=self.WIDTH,
            height=self.HEIGHT + extra,
            children=[
                Column(padding=Insets.all(2 * grid), gap=2 * grid, children=[
                    Row(height=4 * grid, children=[
                        Label(theme, title, size=3 * grid, color=theme.CUIVRE_TEXTE, align="left"),
                        self.close_button,
                    ]),
                    middle,
                    # A box of the size of the button: the message does not move when it hides.
                    Node(height=theme.BUTTON_HEIGHT, children=[self.action_button]),
                    self.message,
                ]),
                Shortcut(pygame.K_ESCAPE, vm.close),
                Ticker(vm.tick),  # the waiting dots, and the time given to leave the party
            ],
        )

    def _status(self) -> Readable[tuple[str, Color]]:
        """The message under the button and its color: the wait, or why the last action failed."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue

        def compute() -> tuple[str, Color]:
            if vm.waiting.value is ProfileWaiting.LEAVE:
                return text("profile_leaving_group"), theme.CUIVRE_TEXTE
            if vm.waiting.value is ProfileWaiting.INVITE:
                return text("profile_waiting_response") + "." * vm.dots.value, theme.CUIVRE_TEXTE
            if vm.leave_error.value is not LeaveError.NONE:
                return text(self.LEAVE_MESSAGE_KEYS[vm.leave_error.value]), theme.ROUGE_HORREUR_CLAIR
            key = self.INVITE_MESSAGE_KEYS.get(vm.message.value)
            return ("" if key is None else text(key)), theme.ROUGE_HORREUR_CLAIR

        return computed(compute, vm.waiting, vm.dots, vm.leave_error, vm.message)
