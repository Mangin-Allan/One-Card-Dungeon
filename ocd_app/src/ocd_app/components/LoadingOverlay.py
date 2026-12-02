import pygame
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from pygame.rect import Rect
from pygame.surface import Surface


class LoadingOverlay:
    """Voile de chargement non-bloquant affiché pendant les requêtes réseau."""

    def __init__(self, theme: Theme, message: str | None = None) -> None:
        self.theme = theme
        if message is None:
            self.i18n = InternationalisationService.getInstance()
            message = self.i18n.getValue("loading_default")
        self.message = message
        self._elapsed_ms = 0

    def update(self, dt_ms: int) -> bool:
        """Fait avancer l'animation des points toutes les 300 ms. Retourne True si redraw requis."""
        prev_dots = (self._elapsed_ms // 300) % 4
        self._elapsed_ms += dt_ms
        new_dots = (self._elapsed_ms // 300) % 4
        return prev_dots != new_dots

    def draw(self, screen: Surface) -> None:
        width, height = screen.get_size()
        veil = Surface((width, height), pygame.SRCALPHA)
        veil.fill((*self.theme.CHARBON, 180))
        screen.blit(veil, (0, 0))

        box = Rect(0, 0, 320, 76)
        box.center = (width // 2, height // 2)
        pygame.draw.rect(screen, self.theme.FER_NOIR, box)
        pygame.draw.rect(screen, self.theme.CUIVRE_CLAIR, box, 2)

        dots = "." * ((self._elapsed_ms // 300) % 4)
        font = self.theme.get_font(self.theme.GRID * 2)
        label = font.render(f"{self.message}{dots}", False, self.theme.OS_CLAIR)
        screen.blit(label, label.get_rect(center=box.center))