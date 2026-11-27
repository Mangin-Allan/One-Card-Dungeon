"""
Caches des calculs du moteur pour l'entraînement (Dijkstra et ligne de vue).

Les cartes font 5x5 et ne changent jamais : les mêmes chemins et les mêmes lignes de vue sont
recalculés des milliers de fois par partie (déplacement des monstres, simulations du beam search).
Ces calculs ne dépendent que des murs de la carte et des positions : leur résultat est gardé.

Les propriétés des modèles (posx, hp, move_total, walkable...) ne font que renvoyer un attribut
privé pydantic, mais pydantic le cherche par un __getattr__ lent (~60 % du temps d'une partie).
Elles lisent ici directement le dictionnaire des attributs privés.

Le moteur (ocd_lib) n'est pas modifié : seules les classes du processus d'entraînement sont
modifiées, par `activer_caches()`. Les résultats restent identiques.
"""

from collections.abc import Callable
from typing import Any

from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer

# Au-delà, le cache est vidé (protection mémoire sur les très longs entraînements).
TAILLE_MAX_CACHE = 500_000

# id(grid) -> (grid, murs) : la grille est gardée pour que son id ne soit jamais réutilisé.
_murs_par_grille: dict[int, tuple[Grid, tuple[tuple[bool, ...], ...]]] = {}
_chemins: dict[tuple[Any, ...], dict[tuple[int, int], int]] = {}
_lignes_de_vue: dict[tuple[Any, ...], bool] = {}
_actif = False


def _murs(grid: Grid) -> tuple[tuple[bool, ...], ...]:
    """Les cases marchables de la grille, calculées une seule fois par grille."""
    connu = _murs_par_grille.get(id(grid))
    if connu is not None and connu[0] is grid:
        return connu[1]
    murs = tuple(tuple(tile.walkable for tile in ligne) for ligne in grid.tiles)
    _murs_par_grille[id(grid)] = (grid, murs)
    return murs


def _avec_cache_chemins(
    original: Callable[..., dict[tuple[int, int], int]],
) -> Callable[..., dict[tuple[int, int], int]]:
    def plus_courts_chemins(
        start_x: int, start_y: int, map: Map, blocked: set[tuple[int, int]] | None = None
    ) -> dict[tuple[int, int], int]:
        cle = (_murs(map.grid), start_x, start_y, frozenset(blocked) if blocked else None)
        resultat = _chemins.get(cle)
        if resultat is None:
            if len(_chemins) > TAILLE_MAX_CACHE:
                _chemins.clear()
            resultat = original(start_x, start_y, map, blocked)
            _chemins[cle] = resultat
        # Les appelants ne font que lire le résultat, mais une copie évite toute surprise.
        return dict(resultat)

    return plus_courts_chemins


def _avec_cache_ligne_de_vue(
    original: Callable[[AbcEntity, AbcEntity, Map], bool],
) -> Callable[[AbcEntity, AbcEntity, Map], bool]:
    def ligne_de_vue(entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
        cle = (_murs(map.grid), entity1.posx, entity1.posy, entity2.posx, entity2.posy)
        resultat = _lignes_de_vue.get(cle)
        if resultat is None:
            if len(_lignes_de_vue) > TAILLE_MAX_CACHE:
                _lignes_de_vue.clear()
            resultat = original(entity1, entity2, map)
            _lignes_de_vue[cle] = resultat
        return resultat

    return ligne_de_vue


# Propriétés qui ne font que `return self._<nom>` (vérifié dans ocd_lib) : lues directement.
PROPRIETES_SIMPLES: dict[type, tuple[str, ...]] = {
    AbcEntity: ("hp", "move", "attack", "defense", "range", "posx", "posy", "name"),
    AbcPlayer: ("move_total", "attack_total", "defense_total", "range_total", "skill_available", "max_hp", "dices"),
    Tile: ("walkable", "spawn_monster", "spawn_player"),
    Map: ("grid", "monsters", "players"),
    Board: ("grids", "current_map", "current_map_index", "players"),
    Grid: ("tiles", "monster"),
}


def _lecture_directe(nom: str, original: property) -> property:
    attribut = "_" + nom
    lecture_lente = original.fget

    def lire(self: Any) -> Any:
        try:
            return self.__pydantic_private__[attribut]
        except (KeyError, TypeError):  # pas encore initialisé : comportement d'origine
            assert lecture_lente is not None
            return lecture_lente(self)

    return property(lire, original.fset, original.fdel, original.__doc__)


def _activer_lecture_directe() -> None:
    for cls, noms in PROPRIETES_SIMPLES.items():
        for nom in noms:
            original = vars(cls).get(nom)
            if isinstance(original, property) and original.fget is not None:
                setattr(cls, nom, _lecture_directe(nom, original))


def activer_caches() -> None:
    """Remplace les calculs de VerifManager par leur version avec cache (une seule fois par processus)."""
    global _actif
    if _actif:
        return
    _actif = True
    # Le Dijkstra est une méthode privée du moteur : remplacée par son nom.
    chemins = VerifManager._get_shortest_paths
    VerifManager._get_shortest_paths = staticmethod(_avec_cache_chemins(chemins))
    VerifManager.has_line_of_sight = staticmethod(_avec_cache_ligne_de_vue(VerifManager.has_line_of_sight))
    _activer_lecture_directe()
