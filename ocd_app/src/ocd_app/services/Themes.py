"""
Graphic charter of One Card Dungeon (worn copper, dark wood, pixel typography).

Only the colors and sizes used by the views are defined here.
A theme is created once and given to the views (no global state).
"""
from importlib.resources import files
from pathlib import Path

import pygame

Color = tuple[int, int, int]


class Theme:
    """
    The colors, the sizes and the fonts shared by all the views.

    Attributes:
        CHARBON, FER_NOIR, CUIVRE, OS_CLAIR, VERT_DE_GRIS, ROUILLE (Color): The palette of the charter.
        CUIVRE_CLAIR, CUIVRE_TEXTE, OR, ROUGE_HORREUR, ROUGE_HORREUR_CLAIR, BOIS_SOMBRE,
        BOIS_BORD, GRIS_TEXTE, GRIS_BORD (Color):
            The variants used by the panels and the buttons.
        VERT_ZONE (Color): The veil over the tiles the player can move to.
        DE_MONSTRE, DE_JOUEUR, DE_PARTENAIRE (Color): The tints of the dice of the entities: the
            monsters, the player of the screen, and the other player (multiplayer).
        GRID (int): All the spacings are multiples of this size in pixels.
        BUTTON_HEIGHT (int): The standard height of a button (touch target >= 44 px).
        FONT_PATH (Path): Where the Pixelify Sans font is searched.

    Methods:
        get_font(self, size: int) -> pygame.font.Font:
            Get the pixel font at the given size.
    """

    CHARBON: Color = (0x10, 0x14, 0x16)
    FER_NOIR: Color = (0x1B, 0x20, 0x23)
    CUIVRE: Color = (0x6F, 0x43, 0x2A)
    OS_CLAIR: Color = (0xE8, 0xE9, 0xE1)
    VERT_DE_GRIS: Color = (0x54, 0x77, 0x6B)
    ROUILLE: Color = (0x9C, 0x65, 0x47)
    OR: Color = (0xD4, 0xAF, 0x37)
    ROUGE_HORREUR: Color = (0x68, 0x19, 0x1D)
    ROUGE_HORREUR_CLAIR: Color = (0xBE, 0x30, 0x30)
    CUIVRE_CLAIR: Color = (0xB1, 0x7B, 0x4D)
    CUIVRE_TEXTE: Color = (0xCC, 0x95, 0x65)
    BOIS_SOMBRE: Color = (0x28, 0x22, 0x1D)
    BOIS_BORD: Color = (0x7D, 0x61, 0x49)
    GRIS_TEXTE: Color = (0xB5, 0xBE, 0xC1)
    GRIS_BORD: Color = (0x3E, 0x49, 0x4C)
    VERT_ZONE: Color = (0x3C, 0xD0, 0x50)
    DE_MONSTRE: Color = (180, 0, 0)
    DE_JOUEUR: Color = (0, 180, 0)
    DE_PARTENAIRE: Color = (0, 90, 200)
    GRID: int = 8  # all the spacings are multiples of 8 px
    BUTTON_HEIGHT: int = 52  # standard height (touch target >= 44 px)
    
    _assets_dir = Path(str(files("ocd_app") / "assets"))
    if not _assets_dir .exists():
        _assets_dir = Path(__file__).resolve().parents[2] / "assets"

    FONT_PATH: Path = _assets_dir  / "fonts" / "return-of-the-boss.ttf"
    def __init__(self) -> None:
        """
        Create a theme. It has to be created after pygame.init(): its fonts are only valid
        until pygame.quit().
        """
        self._fonts: dict[int, pygame.font.Font] = {}

    def get_font(self, size: int) -> pygame.font.Font:
        """
        Get the pixel font at the given size.
        Pixelify Sans is used when the file is in assets/fonts, otherwise the pygame default font.

        Args:
            size (int): The size of the font in pixels.

        Returns:
            pygame.font.Font: The (cached) font.
        """
        if size not in self._fonts:
            if not pygame.font.get_init():
                pygame.font.init()
            path: str | None = None
            if self.FONT_PATH.exists():
                path = str(self.FONT_PATH)
            self._fonts[size] = pygame.font.Font(path, size)
        return self._fonts[size]
