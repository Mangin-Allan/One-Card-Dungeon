"""
Caches des calculs du moteur pour l'entraînement (Dijkstra et ligne de vue).

Les cartes font 5x5 et ne changent jamais : les mêmes chemins et les mêmes lignes de vue sont
recalculés des milliers de fois par partie (déplacement des monstres, simulations du beam search).
Ces calculs ne dépendent que des murs de la carte et des positions : leur résultat est gardé.

Les propriétés des modèles (posx, hp, move_total, walkable...) ne font que renvoyer un attribut
privé pydantic, mais pydantic le cherche par un __getattr__ lent (~60 % du temps d'une partie).
Elles lisent ici directement le dictionnaire des attributs privés.

Les écritures (posx, hp, move_total...) passent aussi par pydantic (__setattr__, puis le setter qui
réécrit l'attribut privé et prévient l'écran) : elles écrivent ici directement l'attribut privé, et ne
préviennent que les entités qui ont des abonnés (aucune pendant l'entraînement).

Les monstres cherchent leur case de tir en se plaçant sur chaque case candidate (MonsterManager) :
le test de portée est fait ici depuis les coordonnées de la case, sans déplacer le monstre.

Les copies des entités pour les simulations (copy_for_simulation, des dizaines de milliers par partie)
passent par model_copy de pydantic : elles copient ici directement leurs attributs privés.

Le moteur (ocd_lib) n'est pas modifié : seules les classes du processus d'entraînement sont
modifiées, par `activer_caches()`. Les résultats restent identiques.
"""

from collections.abc import Callable
from typing import Any, cast

from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer

# Au-delà, le cache est vidé. Les chemins avec cases bloquées (positions des autres entités) varient
# sans fin et pèsent environ 4,5 Ko chacun : avec 500 000, un processus montait vers 2 Go, soit plus
# que la RAM d'un PC pour ses 24 processus (gel puis plantage). 20 000 garde la même vitesse
# (~140 Mo par processus).
TAILLE_MAX_CACHE = 20_000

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


# Setters qui ne font que `self._<nom> = valeur` puis `self._notify_change()` (ou rien) : vérifié dans ocd_lib.
ECRITURES_SIMPLES = frozenset({
    "hp", "move", "attack", "defense", "range", "posx", "posy", "name",
    "move_total", "attack_total", "defense_total", "range_total", "skill_available", "max_hp", "dices",
})


def _activer_ecriture_directe() -> None:
    ecriture_lente = AbcEntity.__setattr__

    def ecrire(self: Any, nom: str, valeur: Any) -> None:
        prives = getattr(self, "__pydantic_private__", None)
        if prives is not None:
            if nom in ECRITURES_SIMPLES and "_" + nom in prives:
                prives["_" + nom] = valeur
                if prives.get("_change_listeners"):
                    self._notify_change()
                return
            if nom in prives:  # attribut privé (_posx, _change_listeners...) : même écriture que pydantic
                prives[nom] = valeur
                return
        ecriture_lente(self, nom, valeur)

    setattr(AbcEntity, "__setattr__", ecrire)


def _copie_rapide(self: Any) -> Any:
    """AbcEntity.copy_for_simulation sans model_copy : mêmes attributs privés (des valeurs immuables), sans abonné."""
    cls = type(self)
    clone = cls.__new__(cls)
    prives = dict(self.__pydantic_private__)
    prives["_change_listeners"] = []
    object.__setattr__(clone, "__dict__", dict(self.__dict__))
    object.__setattr__(clone, "__pydantic_fields_set__", set(self.__pydantic_fields_set__))
    object.__setattr__(clone, "__pydantic_extra__", self.__pydantic_extra__)
    object.__setattr__(clone, "__pydantic_private__", prives)
    return clone


def _cases_de_tir(
    monster: AbcEntity, target: AbcPlayer, map_actuelle: Map, tiles: dict[tuple[int, int], int]
) -> list[tuple[int, int]]:
    """MonsterManager._firing_tiles sans déplacer le monstre : distance et ligne de vue depuis chaque case."""
    portee = monster.range
    tx, ty = target.posx, target.posy
    murs = _murs(map_actuelle.grid)
    tir: list[tuple[int, int]] = []
    for x, y in tiles:
        dx, dy = abs(tx - x), abs(ty - y)
        if min(dx, dy) * 3 + abs(dx - dy) * 2 > portee:
            continue
        cle = (murs, x, y, tx, ty)
        visible = _lignes_de_vue.get(cle)
        if visible is None:
            visible = VerifManager.has_line_of_sight(cast(AbcEntity, _Position(x, y)), target, map_actuelle)
        if visible:
            tir.append((x, y))
    return tir


class _Position:
    """Une case vue comme une entité par la ligne de vue (qui ne lit que posx et posy)."""

    __slots__ = ("posx", "posy")

    def __init__(self, x: int, y: int) -> None:
        self.posx = x
        self.posy = y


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
    _activer_ecriture_directe()
    setattr(AbcEntity, "copy_for_simulation", _copie_rapide)
    setattr(MonsterManager, "_firing_tiles", staticmethod(_cases_de_tir))
