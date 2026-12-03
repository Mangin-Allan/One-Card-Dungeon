"""The main menu of the game."""

from typing import ClassVar

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.InvitePopup import InvitePopup
from ocd_app.components.LoadingOverlay import LoadingOverlay
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.components.ProfilePopup import ProfilePopup
from ocd_app.components.TextLayout import wrap_text
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.view_models.HomeViewModel import HomeAction, HomeMessage, HomeViewModel
from ocd_app.view_models.ProfilePopupViewModel import ProfilePopupViewModel
from ocd_app.views.AbcView import AbcView
from pygame.event import Event
from pygame.font import Font
from pygame.rect import Rect
from pygame.surface import Surface


class HomeView(AbcView):
    """
    Main menu styled after the game's used-copper-and-pixel design.

    Swords appear around the hovered game buttons, and blood around the hovered Quit button.
    The profile icons at the top right show player 1, and player 2 in a party (coop).
    A click on them opens the profile popup, to invite a player.

    Attributes:
        view_model (HomeViewModel): The state of the menu.
        theme (Theme): The graphic charter.

    Methods:
        buttons (property) -> list[Button]:
            The menu buttons, as placed by the last draw.
        profile_center (property) -> tuple[int, int]:
            The center of the profile icon of player 1.
        draw(self) -> None:
            Draw the whole menu.
        handle_event(self, event: Event) -> None:
            Handle the hover and the clicks of the menu, Escape closes the game.
    """

    PROFILE_GAP: int = 80  # between the centers of the two profile icons
    LEADER_RING_GAP: int = 4
    LEADER_RING_WIDTH: int = 3
    LOGOUT_BUTTON_RECT: Rect = Rect(16, 16, 50, 50)
    MESSAGE_KEYS: ClassVar[dict[HomeMessage, str]] = {
        HomeMessage.PARTY_LEADER_START_ONLY: "home_party_leader_start_only",
        HomeMessage.PARTY_LEADER_LOAD_ONLY: "home_party_leader_load_only",
    }

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        self.view_model = HomeViewModel(navigation_manager)
        self._profile_center = (0, 0)
        self._profile_centers: list[tuple[int, int]] = []
        self._profile_radius = 22
        self._popup: ProfilePopup | None = None
        self._invite_popup: InvitePopup | None = None
        self._title_font: Font
        self._body_font: Font
        self._small_font: Font
        self._name_font: Font
        self._buttons: list[Button] = []
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self._logout_button = Button(
            self.LOGOUT_BUTTON_RECT.copy(),
            self.theme,
            "",
            self._logout,
        )
        self._logout_button.enabled = bool(self.view_model.session.player)

        # Initialise la connexion au lobby dès l'arrivée sur l'accueil si connecté
        if self.view_model.session.player:
            IPartyService.instance()

        raw_sword = AssetManager.instance().get("attack")
        if raw_sword is None:
            raise FileNotFoundError("L'asset 'attack' est introuvable dans l'AssetManager.")
        self._sword_asset = pygame.transform.scale(raw_sword.convert_alpha(), (32, 32))
        self._mirrored_sword_asset = pygame.transform.flip(self._sword_asset, True, False)
        raw_logout = AssetManager.instance().get("logout")
        if raw_logout is None:
            raise FileNotFoundError("L'asset 'logout' est introuvable dans l'AssetManager.")
        self._logout_asset = pygame.transform.scale(raw_logout.convert_alpha(), (24, 24))
        self._loading: LoadingOverlay | None = None

        self.menu_items = [
            self.i18n.getValue("home_new_game_button"),
            self.i18n.getValue("home_load_game_button"),
            self.i18n.getValue("home_leaderboard_button"),
        ]
        if self.view_model.session.is_admin:
            self.menu_items.append(self.i18n.getValue("home_admin_users_button"))
        self.menu_items.extend((
            self.i18n.getValue("home_setting_button"),
            self.i18n.getValue("home_quit_button"),
        ))
        super().__init__(screen, navigation_manager)

    def _create_fonts(self) -> None:
        self._title_font = self.theme.get_font(self.theme.GRID * 5)
        self._body_font = self.theme.get_font(self.theme.GRID * 2)
        self._small_font = self.theme.get_font(self.theme.GRID)
        self._name_font = self.theme.get_font(self.theme.GRID * 2)

    def _draw_text(
        self, text: str, font: Font, color: tuple[int, int, int], position: tuple[int, int]
    ) -> None:
        """
        Draw a text at a position.

        Args:
            text (str): The text.
            font (Font): The font.
            color (tuple[int, int, int]): The color.
            position (tuple[int, int]): The top left corner of the text.
        """
        self.screen.blit(font.render(text, False, color), position)

    def _draw_blood_splatter(self, button_rect: Rect) -> None:
        blood = self.theme.ROUGE_HORREUR_CLAIR
        dark_blood = self.theme.ROUGE_HORREUR
        left, top, right, bottom = button_rect.left, button_rect.top, button_rect.right, button_rect.bottom

        drops = (
            (left + 18, top - 8, 4),
            (left + 37, top - 4, 2),
            (right - 22, top - 7, 3),
            (right + 8, top + 16, 3),
            (right + 4, bottom - 10, 2),
            (left - 7, bottom - 14, 3),
            (left + 58, bottom + 7, 3),
        )
        for x, y, radius in drops:
            pygame.draw.circle(self.screen, blood, (x, y), radius)

        pygame.draw.polygon(
            self.screen,
            dark_blood,
            ((left + 74, top - 2), (left + 81, top - 2), (left + 77, top + 9)),
        )
        pygame.draw.polygon(
            self.screen,
            blood,
            ((right - 55, bottom - 1), (right - 47, bottom - 1), (right - 51, bottom + 13)),
        )

    def _draw_hover_swords(self, button_rect: Rect) -> None:
        sword_y = button_rect.centery - self._sword_asset.get_height() // 2
        left_sword = Rect(
            button_rect.left - self._sword_asset.get_width() - 12,
            sword_y,
            self._sword_asset.get_width(),
            self._sword_asset.get_height(),
        )
        right_sword = Rect(
            button_rect.right + 12,
            sword_y,
            self._mirrored_sword_asset.get_width(),
            self._mirrored_sword_asset.get_height(),
        )
        self.screen.blit(self._mirrored_sword_asset, left_sword)
        self.screen.blit(self._sword_asset, right_sword)

    def draw(self) -> None:
        """Draw the whole menu from the state: frame, profile, title, buttons and footer."""
        self._create_fonts()
        width, height = self.screen.get_size()
        self._draw_decor()

        margin = 0

        self._draw_profiles(width, margin)

        title_lines = (
            self.i18n.getValue("home_title_one_card"),
            self.i18n.getValue("home_title_dungeon"),
        )
        title_y = margin + 92
        for line_index, title_line in enumerate(title_lines):
            title_surface = self._title_font.render(title_line, False, self.theme.OS_CLAIR)
            title_rect = title_surface.get_rect(
                center=(width // 2, title_y + line_index * self.theme.GRID * 5)
            )
            self.screen.blit(title_surface, title_rect)
        button_width = min(390, width - margin * 4)
        gap = self.theme.GRID
        first_y = margin + 202
        footer_y = height - margin - 30
        available_height = footer_y - first_y - self.theme.GRID * 2
        button_height = min(
            self.theme.BUTTON_HEIGHT,
            max(
                self.theme.GRID * 4,
                (available_height - gap * (len(self.menu_items) - 1)) // len(self.menu_items),
            ),
        )
        button_x = (width - button_width) // 2
        self._buttons = []

        for index, label in enumerate(self.menu_items):
            rect = Rect(button_x, first_y + index * (button_height + gap), button_width, button_height)
            button = Button(
                rect,
                self.theme,
                label,
                lambda index=index: self._activate_button(index),
            )
            self._buttons.append(button)
            hovered = index == self.view_model.hovered_button
            is_quit = index == len(self.menu_items) - 1
            fill = (
                self.theme.ROUGE_HORREUR if is_quit and hovered else
                self.theme.CUIVRE if hovered else self.theme.BOIS_SOMBRE
            )
            border = (
                self.theme.ROUGE_HORREUR_CLAIR if is_quit and hovered else
                self.theme.CUIVRE_CLAIR if hovered else self.theme.CUIVRE
            )
            PixelFrame(rect, self.theme, fill, border, decorative_corners=False).draw(self.screen)
            label_surface = self._body_font.render(label, False, self.theme.OS_CLAIR)
            self.screen.blit(label_surface, label_surface.get_rect(center=rect.center))
            if hovered and (index == 0 or index == 1): # pas très propre mais relativement passable
                self._draw_hover_swords(rect)
            if is_quit and hovered:
                self._draw_blood_splatter(rect)

        self._draw_text(self.i18n.getValue("home_copyright"), self._body_font, self.theme.GRIS_TEXTE, (margin + 30, footer_y))
        if self.view_model.message is not HomeMessage.NONE:
            message_text = self.i18n.getValue(self.MESSAGE_KEYS[self.view_model.message])
            message = self._small_font.render(message_text, False, self.theme.CUIVRE_TEXTE)
            self.screen.blit(message, message.get_rect(midright=(width - margin - 30, footer_y + 6)))

        if self._logout_button.enabled:
            self._logout_button.draw(self.screen)
            self.screen.blit(
                self._logout_asset,
                self._logout_asset.get_rect(center=self._logout_button.rect.center),
            )
        if self._popup is not None:
            self._popup.draw(self.screen)
        if self._invite_popup is not None:
            self._invite_popup.draw(self.screen)

    def _draw_profiles(self, width: int, margin: int) -> None:
        profiles = self.view_model.profiles
        if not profiles:
            self._profile_centers = []
            self._profile_center = (0, 0)
            return
        self._profile_centers = self._profile_centers_for(width, len(profiles), margin)
        self._profile_center = self._profile_centers[0]
        hovered = self.view_model.profile_hovered
        leader = self.view_model.party_leader
        fill = self.theme.CUIVRE if hovered else self.theme.FER_NOIR
        border = self.theme.CUIVRE_CLAIR if hovered else self.theme.CUIVRE
        bounds = self._profile_name_bounds(width)
        name_lines = [
            wrap_text(pseudo, self._name_font, right - left)
            for pseudo, (left, right) in zip(profiles, bounds, strict=True)
        ]
        for index, ((x, y), pseudo) in enumerate(zip(self._profile_centers, profiles, strict=True)):
            if pseudo == leader:
                pygame.draw.circle(
                    self.screen,
                    self.theme.OR,
                    (x, y),
                    self._profile_radius + self.LEADER_RING_GAP,
                    self.LEADER_RING_WIDTH,
                )
            pygame.draw.circle(self.screen, fill, (x, y), self._profile_radius)
            pygame.draw.circle(self.screen, border, (x, y), self._profile_radius, 1)
            pygame.draw.circle(self.screen, self.theme.OS_CLAIR, (x, y - 6), 5)
            pygame.draw.ellipse(self.screen, self.theme.OS_CLAIR, Rect(x - 10, y + 1, 20, 12))
            left, right = bounds[index]
            for line_index, line in enumerate(name_lines[index]):
                name = self._name_font.render(line, False, self.theme.GRIS_TEXTE)
                self.screen.blit(
                    name,
                    name.get_rect(
                        midtop=(
                            (left + right) // 2,
                            y + self._profile_radius + 4 + line_index * self._name_font.get_linesize(),
                        )
                    ),
                )

    def _profile_centers_for(
        self, width: int, profile_count: int, margin: int = 0
    ) -> list[tuple[int, int]]:
        right_center = (width - margin - 48, margin + 42)
        return [
            (
                right_center[0] - (profile_count - 1 - index) * self.PROFILE_GAP,
                right_center[1],
            )
            for index in range(profile_count)
        ]

    def _profile_name_bounds(
        self, width: int, centers: list[tuple[int, int]] | None = None
    ) -> list[tuple[int, int]]:
        """Split available screen width into non-overlapping name areas for the profiles."""
        profile_centers = self._profile_centers if centers is None else centers
        if not profile_centers:
            return []
        half_gap = self.PROFILE_GAP // 2
        return [
            (max(0, x - half_gap), min(width, x + half_gap))
            for x, _ in profile_centers
        ]

    @property
    def buttons(self) -> list[Button]:
        return self._buttons

    @property
    def profile_center(self) -> tuple[int, int]:
        return self._profile_center

    # --- dirty regions -------------------------------------------------------

    def _button_area(self, index: int) -> Rect | None:
        if not 0 <= index < len(self._buttons):
            return None
        sword_reach = self._sword_asset.get_width() + 12
        return self._buttons[index].rect.inflate(2 * sword_reach + 4, 2 * 14)

    def _profile_area(self) -> Rect:
        width = self.screen.get_width()
        ring_extent = self.LEADER_RING_GAP + self.LEADER_RING_WIDTH
        profiles = self.view_model.profiles
        centers = self._profile_centers_for(width, len(profiles))
        left = max(
            0,
            width
            - 48
            - (max(len(profiles), 2) - 1) * self.PROFILE_GAP
            - self.PROFILE_GAP // 2
            - self._profile_radius
            - ring_extent,
        )
        bounds = self._profile_name_bounds(width, centers)
        name_lines = max(
            (
                len(wrap_text(pseudo, self._name_font, right - left))
                for pseudo, (left, right) in zip(profiles, bounds, strict=True)
            ),
            default=0,
        )
        name_bottom = 42 + self._profile_radius + 4 + name_lines * self._name_font.get_linesize()
        height = max(
            42 + self._profile_radius + ring_extent + 4 + 2 * self.theme.GRID + 4,
            name_bottom + 4,
        )
        return Rect(left, 0, width - left, height)

    def _profile_hit(self, position: tuple[int, int]) -> bool:
        x, y = position
        return any(
            (x - center_x) ** 2 + (y - center_y) ** 2 <= self._profile_radius**2
            for center_x, center_y in self._profile_centers
        )

    def _footer_area(self) -> Rect:
        width, height = self.screen.get_size()
        return Rect(0, height - 34, width, 24)

    # --- events & update -----------------------------------------------------

    def handle_event(self, event: Event) -> None:
        if self._loading is not None:
            return
        if self._invite_popup is not None:
            self._handle_invite_popup_event(self._invite_popup, event)
            return
        if self._popup is not None:
            self._handle_popup_event(self._popup, event)
            return

        if event.type == pygame.MOUSEMOTION:
            profile_hovered = self._profile_hit(event.pos)
            logout_hover_changed = (
                self._logout_button.enabled and self._logout_button.update_hover(event.pos)
            )
            hovered_button = next(
                (index for index, button in enumerate(self._buttons) if button.contains(event.pos)),
                -1,
            )
            previous_button = self.view_model.hovered_button
            previous_profile = self.view_model.profile_hovered
            if (
                hovered_button == previous_button
                and profile_hovered == previous_profile
                and not logout_hover_changed
            ):
                return
            self.view_model.update_hover(hovered_button, profile_hovered)
            dirty: list[Rect] = []
            if logout_hover_changed:
                dirty.append(self._logout_button.rect)
            if hovered_button != previous_button:
                dirty += [area for area in (self._button_area(previous_button),
                                            self._button_area(hovered_button)) if area]
            if profile_hovered != previous_profile:
                dirty.append(self._profile_area())
            self.refresh_rects(dirty)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._logout_button.click(event.pos):
                return
            if self.view_model.profile_hovered:
                if self.view_model.activate_profile() is HomeAction.PROFILE:
                    self._open_popup()
            else:
                for button in self._buttons:
                    if button.click(event.pos):
                        break
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    def update(self, dt_ms: int) -> None:
        """Traite les notifications réseau reçues en arrière-plan (invitations et mises à jour de groupe)."""
        if not self.view_model.session.player:
            return

        service = IPartyService.instance()
        dirty: list[Rect] = []

        if self._loading is not None:
            if self._loading.update(dt_ms):
                self.refresh()
            bridge = getattr(service, "bridge", None)
            if bridge is None or bridge.is_connected:
                self._loading = None
                self.refresh()
            return

        # 1. Réception d'une invitation chez le Joueur 2 -> ouvre InvitePopup
        pending = getattr(service, "pending_invites", None)
        if pending and self._invite_popup is None and self._popup is None:
            invite_data = pending.pop(0)
            self._invite_popup = InvitePopup(self.screen.get_rect().center, self.theme, invite_data)
            dirty.append(self._invite_popup.rect)

        # 2. Suivi de la réponse chez le Joueur 1 -> met à jour ou ferme ProfilePopup
        if self._popup is not None:
            dirty.extend(self._popup.update(dt_ms))
            if self._popup.closed:
                dirty.extend([self._popup.rect, self._profile_area()])
                self._popup = None

        # 3. Synchronise le partenaire dans Session dès que le groupe est mis à jour
        party = getattr(service, "party", {})
        members = party.get("members", [])
        me = self.view_model.session.player
        partners = [m for m in members if m != me]
        new_partner = partners[0] if partners else None
        if self.view_model.session.partner != new_partner:
            self.view_model.session.partner = new_partner
            dirty.append(self._profile_area())

        if dirty:
            self.refresh_rects(dirty)

        # 4. Téléporte l'invité sur l'écran de configuration dès que le chef ouvre New Game ;
        #    pour Load Game, l'invité reste au menu et rejoint la partie quand le chef l'a chargée.
        if self.view_model.join_loaded_game():
            return
        if party.get("in_setup") and party.get("leader") != me and party.get("launch_mode") == "newGame":
            from ocd_app.views.NewGameView import NewGameView
            self.navigation_manager.goto(lambda screen, mgr: NewGameView(screen, mgr, player_count=2))
            return



    # --- popups --------------------------------------------------------------

    def _open_popup(self) -> None:
        view_model = ProfilePopupViewModel(session=self.view_model.session)
        self._popup = ProfilePopup(self.screen.get_rect().center, self.theme, view_model)
        previous_button = self.view_model.hovered_button
        self.view_model.update_hover(-1, False)
        dirty = [self._popup.rect, self._profile_area()]
        button_area = self._button_area(previous_button)
        if button_area is not None:
            dirty.append(button_area)
        self.refresh_rects(dirty)

    def _handle_popup_event(self, popup: ProfilePopup, event: Event) -> None:
        dirty = popup.handle_event(event)
        if popup.closed:
            self._popup = None
            dirty = [popup.rect, self._profile_area()]
        self.refresh_rects(dirty)

    def _handle_invite_popup_event(self, popup: InvitePopup, event: Event) -> None:
        dirty = popup.handle_event(event)
        if popup.closed:
            self._invite_popup = None
            if getattr(popup, "accepted", False):
                self._loading = LoadingOverlay(self.theme, self.i18n.getValue("home_joining"))
                self.refresh()
                return
            dirty = [popup.rect, self._profile_area()]
        self.refresh_rects(dirty)

    def _activate_button(self, index: int) -> None:
        if index < 0:
            return
        action = self.view_model.activate_button(index)
        if action is HomeAction.QUIT:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            return
        if self.navigation_manager.current_view is self:
            self.refresh_rects([self._footer_area()])

    def _logout(self) -> None:
        """Dissolve the party if needed, then return to login even if the server is unavailable."""
        auth = IAuthService.instance()
        service = IPartyService.instance()
        if auth.session.partner is not None:
            service.leave_party_and_wait()

        auth.logout()
        IPartyService.reset()

        from ocd_app.views.LoginView import LoginView

        self.navigation_manager.goto(LoginView)