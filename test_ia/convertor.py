import os

import numpy as np
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.Monster import Monster

# Features de placement dans S_reward : portée et move du joueur comparés à ceux des monstres de
# l'étage suivant. Sans elles, Move et Range n'ont qu'une feature chacun (leur stat brute), donc un
# bonus fixe qui ne dépend jamais des monstres à venir : l'IA ne peut pas voir à quoi elles servent.
# False : vecteur d'origine (14 features), pour comparer les deux versions à l'entraînement.
FEATURES_PLACEMENT = True
# Features relatives dans S_action : menace mesurée selon le move, la portée et l'attaque des
# monstres face à la position et aux PV du joueur. Sans elles, la menace est tout ou rien
# (_threat_attack) : rester à 1 ou à 6 cases hors de la zone d'un monstre vaut pareil, donc l'IA
# n'a aucun repère pour se placer juste hors de portée. Elles dépendent de la position : une
# feature fixe pendant tout le tour (ex. écart de portée) s'annulerait entre les actions comparées.
# False : vecteur de 19 features, pour comparer les deux versions à l'entraînement.
FEATURES_RELATIVES = True
# Features du prochain tour dans S_action : le plateau est noté après la riposte des monstres, donc
# au début du tour suivant. Elles disent ce que le joueur pourra y faire avec un dé moyen : frapper
# (les monstres reculent pour tirer de loin, il faut d'abord réduire l'écart), annuler la riposte,
# tuer, ou se replier hors de portée.
FEATURES_PROCHAIN_TOUR = True
# Choix des dés par simulation complète du tour pour chaque assignation (les poids S_dices ne
# servent alors pas : la planification note les tours avec les poids S_action).
PLANIFIER_DES = True
# Feature du skill dans S_action : 1 si le skill de la classe peut encore servir. Chaque classe a son
# génome (même vecteur) : son poids est la valeur de garder le skill, donc le coût de le dépenser.
FEATURE_SKILL = True
# Feature des étages restants dans S_reward : la durée moyenne pour vider chaque étage restant (PV et
# nombre des monstres, divisés par les dégâts par tour avec l'attaque du joueur), lue sur la carte jouée.
# Sans elle, un build tout en défense arrive avec 1 d'attaque face à 3 monstres en défense 4 ou à une
# défense de 7 (morts aux étages 6 et 11, timeouts de la sim 019). La durée n'est pas linéaire en
# attaque : c'est ce que player.attack / 6 ne dit pas. Moyenne et non maximum : le pire étage serait
# toujours le même (3 monstres en défense 7 en Medium) et les autres ne compteraient pas.
# Remplace la durée pour tuer le monstre le plus défensif (sim 020).
FEATURE_ETAGES_RESTANTS = True
# Pendant défense de la feature précédente : les dégâts moyens par tour de chaque étage restant (attaque et
# nombre des monstres contre la défense du joueur). Sans elle, seule l'attaque voyait les étages à venir,
# la défense ne voyait que le prochain : sims 021 et 023, 26 à 30 % de morts au Demon de l'étage 12.
FEATURE_DEGATS_RESTANTS = True
# Skill du Ranger dans S_reward : la chance au dé que la portée plus le dé du skill dépasse la portée du
# prochain monstre (0 pour une classe sans ce skill). Sans elle, le choix des récompenses ne voit que la
# portée de base : le Ranger (portée 2) ne prenait jamais de portée (sims 025 et 027).
FEATURE_SKILL_PORTEE = True
# Mode duo (OCD_MODE=duo, mis par le lanceur : python test_ia/distributed_trainer_duo.py <Classe>) :
# deux joueurs sur les cartes twoPlayer, un couple de génomes entraîné depuis des poids aléatoires.
# Vecteur « cooperation » (réglage du bot d'ocd_lib, seul à le calculer : voir duo.py) : les features
# solo gardent leur sens (menace de tous les monstres : ne compter que ceux qui ciblent le joueur faisait
# passer le génome Ranger 028 joué à deux de 4 étages à 2, sim duo 018 morte à l'étage 2), plus 10 features
# d'action (menace et menace mortelle sur le partenaire, équipe en danger, part des monstres sur moi,
# monstres que les deux frappent, que le partenaire peut achever, distance, et ma menace quand le
# partenaire est mort) et 4 de récompense (percer et encaisser en équipe, durée de l'étage à deux,
# builds semblables). Il remplace les features partenaire des sims duo 001 à 017, ajoutées à un vecteur
# solo : un génome solo mis à deux plafonnait à ~17 % de victoires et le GA n'en sortait pas (sim duo 017).
FEATURES_DUO = os.environ.get("OCD_MODE") == "duo"
# Retire du génome les poids qui ne changent aucun choix : S_dices quand PLANIFIER_DES est vrai, et
# level_progress (même étage pour toutes les actions comparées d'un tour, donc il s'annule).
SANS_POIDS_INUTILES = True
# Valeur moyenne d'un dé : le move d'un tour est move de base + dé (la portée, elle, n'a pas de dé).
DE_MOYEN = 3.5

DICE_VEC_SIZE = 0 if SANS_POIDS_INUTILES and PLANIFIER_DES else 6
ACTION_VEC_SIZE = (
    19 - (1 if SANS_POIDS_INUTILES else 0) + (3 if FEATURES_RELATIVES else 0) + (4 if FEATURES_PROCHAIN_TOUR else 0)
    + (1 if FEATURE_SKILL else 0) + (10 if FEATURES_DUO else 0)
)
REWARD_VEC_SIZE = (
    14 + (4 if FEATURES_PLACEMENT else 0) + (1 if FEATURE_ETAGES_RESTANTS else 0)
    + (1 if FEATURE_DEGATS_RESTANTS else 0) + (1 if FEATURE_SKILL_PORTEE else 0)
    + (4 if FEATURES_DUO else 0)
)
GENOME_SIZE = DICE_VEC_SIZE + ACTION_VEC_SIZE + REWARD_VEC_SIZE  # 47 avec tous les réglages actuels, 61 en duo

# Réglages écrits avec chaque génome : le bot du jeu (ocd_lib.ai.FeatureConfig) construit les
# mêmes vecteurs que l'entraînement. lethal_mean_defense : menace mortelle avec la défense moyenne.
FEATURES_GENOME = {
    "level_progress": not SANS_POIDS_INUTILES,
    "relatives": FEATURES_RELATIVES,
    "next_turn": FEATURES_PROCHAIN_TOUR,
    "lethal_mean_defense": True,
    "placement": FEATURES_PLACEMENT,
    "skill": FEATURE_SKILL,
    "etages_restants": FEATURE_ETAGES_RESTANTS,
    "degats_restants": FEATURE_DEGATS_RESTANTS,
    "skill_portee": FEATURE_SKILL_PORTEE,
    "cooperation": FEATURES_DUO,
    "dice_weights": DICE_VEC_SIZE,
}

def features_differentes(features: dict[str, object] | None) -> list[str]:
    """
    Les réglages d'un génome qui diffèrent du code actuel (vide s'ils sont égaux ou inconnus).
    Deux génomes de même taille peuvent avoir des features différentes (sims 020 et 021 : 45 poids) :
    les rejouer avec le code actuel donnerait un faux résultat sans erreur.
    """
    if features is None:
        return []
    cles = set(features) | set(FEATURES_GENOME)
    return sorted(cle for cle in cles if features.get(cle, False) != FEATURES_GENOME.get(cle, False))


DISTANCE_MAX = 15.0
# Marge de menace au-delà de laquelle être plus loin ne change plus rien, en points de déplacement
# comme optimal_travel (2 par case orthogonale, 3 en diagonale) : environ 3 cases.
MARGE_MENACE_MAX = 6.0
# Nombre de cases de repli hors menace à partir duquel en avoir plus ne change plus rien.
REPLI_MAX = 8.0
TOURS_MOITIE = 15.0
TOURS_SANS_COUP = 200.0

SCHEMA_METADATA = {
    "weights_dices": [
        {
            "index": 0,
            "name": "move_total",
            "description": "Statistique totale de déplacement (Move base + dé assigné / 12.0)",
            "neg_1": "Évite de mettre des gros dés en Move (privilégie Attack ou Defense)",
            "pos_1": "Priorise l'allocation d'un gros dé en Move pour la mobilité",
        },
        {
            "index": 1,
            "name": "attack_total",
            "description": "Statistique totale d'attaque (Attack base + dé assigné / 12.0)",
            "neg_1": "Évite de mettre des gros dés en Attack (privilégie Move ou Defense)",
            "pos_1": "Priorise l'allocation d'un gros dé en Attack",
        },
        {
            "index": 2,
            "name": "defense_total",
            "description": "Statistique totale de défense (Defense base + dé assigné / 12.0)",
            "neg_1": "Sacrifie la Defense (met le plus petit dé en défense)",
            "pos_1": "Priorise l'allocation d'un gros dé en Defense pour encaisser",
        },
        {
            "index": 3,
            "name": "piercing_attacks_possible",
            "description": "Nombre d'attaques perçantes possibles (attack_total // monster.defense / 3.0)",
            "neg_1": "Ignore les seuils de division entière (gaspille de l'attaque au-dessus du palier)",
            "pos_1": "Cherche activement à franchir les paliers multiples de la défense ennemie",
        },
        {
            "index": 4,
            "name": "can_reach_and_hit",
            "description": "1.0 si le joueur peut atteindre et frapper au moins un monstre ce tour (Dijkstra + Range)",
            "neg_1": "Évite les assignations de dés permettant d'engager le combat ce tour",
            "pos_1": "Alloue juste assez de Move pour entrer à portée de tir sans gaspiller le dé",
        },
        {
            "index": 5,
            "name": "survival_shield_score",
            "description": "Score de survie face aux menaces réelles (1 - expected_dmg/6 + 0.2 si invulnérable)",
            "neg_1": "Ignore l'atténuation des dégâts ennemis par la défense",
            "pos_1": "Alloue en priorité le dé nécessaire en Defense pour réduire ou annuler les dégâts subis",
        },
    ],
    "weights_action": [
        # --- Bloc 1 : État du joueur en combat (10 features) ---
        {
            "index": 0,
            "name": "hp_ratio",
            "description": "Ratio de PV actuels du joueur (hp / max_hp)",
            "neg_1": "Néglige la perte de PV après riposte",
            "pos_1": "Préserve chaque PV après la riposte ennemie",
        },
        {
            "index": 1,
            "name": "hp_missing_sq",
            "description": "Déficit quadratique de PV ((1 - hp / max_hp)^2)",
            "neg_1": "Pénalise de plus en plus fortement les dégâts subis quand les PV sont déjà bas",
            "pos_1": "Accepte de prendre des dégâts même à bas PV",
        },
        {
            "index": 2,
            "name": "critical_hp",
            "description": "Signal d'urgence vitale (1.0 si hp <= 2, sinon 0.0)",
            "neg_1": "Évite à tout prix de tomber à 2 PV ou moins après la riposte ennemie",
            "pos_1": "Ignore le seuil critique de 2 PV",
        },
        {
            "index": 3,
            "name": "free_neighbors",
            "description": "Proportion de cases adjacentes orthogonales marchables (/ 4.0)",
            "neg_1": "Préfère se coller aux murs / coins",
            "pos_1": "Préfère les cases dégagées au centre",
        },
        {
            "index": 4,
            "name": "remaining_move",
            "description": "Points de déplacement restants ce tour (move_total / 12.0)",
            "neg_1": "Consomme volontiers tout son mouvement pour se déplacer",
            "pos_1": "Conserve ses points de mouvement",
        },
        {
            "index": 5,
            "name": "remaining_attack",
            "description": "Points d'attaque restants ce tour (attack_total / 12.0)",
            "neg_1": "Dépense ses points d'attaque dès qu'une attaque est valide",
            "pos_1": "Garde ses points d'attaque sans attaquer",
        },
        {
            "index": 6,
            "name": "real_incoming_damage",
            "description": "Dégâts réels subis immédiatement via LoS et portée ennemie (/ 6.0)",
            "neg_1": "Fuit les cases exposées au tir ennemi immédiat",
            "pos_1": "S'expose volontairement aux tirs ennemis",
        },
        {
            "index": 7,
            "name": "threat_damage",
            "description": "Dégâts potentiels après déplacement des monstres à leur tour (/ 6.0)",
            "neg_1": "Anticipe le déplacement des monstres et reste hors de leur portée future",
            "pos_1": "Ignore la capacité des monstres à se rapprocher puis frapper",
        },
        {
            "index": 8,
            "name": "is_completely_safe",
            "description": "1.0 si aucun monstre vivant n'a de ligne de vue et portée sur le joueur",
            "neg_1": "Cherche le contact direct même s'il risque de prendre des dégâts",
            "pos_1": "Cherche activement à terminer son tour hors de portée / hors LoS des ennemis",
        },
        {
            "index": 9,
            "name": "level_progress",
            "description": "Progression dans le donjon (étage / total)",
            "neg_1": "Début du donjon (premiers étages)",
            "pos_1": "Fin du donjon (derniers étages)",
        },
        # --- Bloc 2 : Menaces agrégées et invariantes par permutation (9 features) ---
        {
            "index": 10,
            "name": "alive_monsters_ratio",
            "description": "Proportion de monstres encore vivants sur l'étage (count / 4.0)",
            "neg_1": "Incite fortement à achever les monstres",
            "pos_1": "Maintient les monstres en vie",
        },
        {
            "index": 11,
            "name": "sum_monsters_hp_ratio",
            "description": "Somme normalisée des PV des monstres vivants (sum(hp / base_hp) / 4.0)",
            "neg_1": "Incite à infliger un maximum de dégâts aux monstres",
            "pos_1": "Évite d'endommager les monstres",
        },
        {
            "index": 12,
            "name": "min_monster_hp_ratio",
            "description": "Ratio de PV du monstre vivant le plus entamé (0.0 si aucun)",
            "neg_1": "Focus le monstre déjà blessé pour le tuer au plus vite",
            "pos_1": "Disperse ses attaques",
        },
        {
            "index": 13,
            "name": "weakest_in_range_hp_ratio",
            "description": "Ratio de PV du monstre le plus faible à portée de tir (1.0 si aucun à portée)",
            "neg_1": "Se place à portée du monstre le plus faible pour le finir",
            "pos_1": "Ignore les cibles faibles à portée",
        },
        {
            "index": 14,
            "name": "min_monster_path_dist",
            "description": "Coût de trajet réel (Dijkstra, murs contournés) vers le monstre le plus proche (/ 15.0)",
            "neg_1": "Se rapproche réellement du monstre le plus proche en contournant les murs",
            "pos_1": "Garde ses distances de trajet vis-à-vis du monstre le plus proche (kiting)",
        },
        {
            "index": 15,
            "name": "mean_monster_dist",
            "description": "Distance géométrique pondérée moyenne vers tous les monstres vivants (/ 15.0)",
            "neg_1": "Reste proche du groupe de monstres",
            "pos_1": "S'éloigne globalement du groupe de monstres",
        },
        {
            "index": 16,
            "name": "can_hit_count",
            "description": "Proportion de monstres à portée et en ligne de vue du joueur (/ 4.0)",
            "neg_1": "Évite d'avoir des monstres à portée",
            "pos_1": "Se place pour avoir des cibles à portée de tir",
        },
        {
            "index": 17,
            "name": "can_be_hit_count",
            "description": "Proportion de monstres ayant le joueur à portée et en ligne de vue (/ 4.0)",
            "neg_1": "Évite d'être exposé à plusieurs monstres simultanément",
            "pos_1": "Accepte l'exposition multiple",
        },
        {
            "index": 18,
            "name": "has_kiting_advantage",
            "description": "1.0 si au moins un monstre est à portée de tir sans pouvoir riposter",
            "neg_1": "Ignore l'avantage de portée / couverture",
            "pos_1": "Recherche le spot de kiting (tire sans pouvoir être touché en retour)",
        },
    ],
    "weights_reward": [
        {
            "index": 0,
            "name": "hp_ratio",
            "description": "Ratio de PV après l'action de récompense (1.0 si RewardHpAction)",
            "neg_1": "Préfère améliorer une statistique plutôt que de se soigner",
            "pos_1": "Privilégie le soin dès que des PV ont été perdus",
        },
        {
            "index": 1,
            "name": "hp_missing_sq",
            "description": "Déficit quadratique de PV ((1 - hp / max_hp)^2, tombe à 0 si RewardHpAction)",
            "neg_1": "Force le soin de manière non-linéaire uniquement quand les PV sont vraiment bas",
            "pos_1": "Ignore le déficit quadratique de PV",
        },
        {
            "index": 2,
            "name": "critical_hp",
            "description": "Signal d'urgence vitale (1.0 si hp <= 2, sinon 0.0)",
            "neg_1": "Force le soin d'urgence dès que les PV tombent à 2 ou moins",
            "pos_1": "Ignore le seuil critique de 2 PV",
        },
        {
            "index": 3,
            "name": "base_move",
            "description": "Statistique permanente de Move (/ 6.0) après RewardStatAction(move=1)",
            "neg_1": "Évite d'améliorer Move",
            "pos_1": "Priorise l'amélioration permanente de Move",
        },
        {
            "index": 4,
            "name": "base_attack",
            "description": "Statistique permanente d'Attack (/ 6.0) après RewardStatAction(attack=1)",
            "neg_1": "Évite d'améliorer Attack",
            "pos_1": "Priorise l'amélioration permanente d'Attack",
        },
        {
            "index": 5,
            "name": "base_defense",
            "description": "Statistique permanente de Defense (/ 6.0) après RewardStatAction(defense=1)",
            "neg_1": "Évite d'améliorer Defense",
            "pos_1": "Priorise l'amélioration permanente de Defense",
        },
        {
            "index": 6,
            "name": "base_range",
            "description": "Statistique permanente de Range (/ 6.0) après RewardStatAction(range=1)",
            "neg_1": "Évite d'améliorer Range",
            "pos_1": "Priorise l'amélioration permanente de Range (favorise le kiting)",
        },
        {
            "index": 7,
            "name": "can_pierce_next_on_avg_die",
            "description": "1.0 si (attack + 4) >= défense des monstres de l'étage suivant",
            "neg_1": "Ignore le seuil d'armure de l'étage suivant",
            "pos_1": "Force l'upgrade d'Attack si nécessaire pour percer l'armure suivante",
        },
        {
            "index": 8,
            "name": "can_tank_next_on_avg_die",
            "description": "1.0 si (defense + 4) >= attaque des monstres de l'étage suivant",
            "neg_1": "Ignore l'attaque du monstre de l'étage suivant",
            "pos_1": "Force l'upgrade de Defense si nécessaire pour encaisser l'étage suivant",
        },
        {
            "index": 9,
            "name": "die_chance_pierce_next",
            "description": "Probabilité sur 1d6 de percer l'armure de l'étage suivant",
            "neg_1": "Ignore la probabilité de percer au prochain étage",
            "pos_1": "Valorise les paliers d'Attack qui augmentent les faces gagnantes au dé",
        },
        {
            "index": 10,
            "name": "die_chance_tank_next",
            "description": "Probabilité sur 1d6 d'annuler l'attaque d'un monstre de l'étage suivant",
            "neg_1": "Ignore la probabilité d'annuler les dégâts au prochain étage",
            "pos_1": "Valorise les paliers de Defense qui augmentent les faces défensives",
        },
        {
            "index": 11,
            "name": "next_expected_damage",
            "description": "Dégâts moyens attendus par tour à l'étage suivant (/ 6.0)",
            "neg_1": "Réduit les dégâts futurs en upgradant la défense",
            "pos_1": "Ignore les dégâts futurs",
        },
        {
            "index": 12,
            "name": "next_turns_outlook",
            "description": "Estimation continue des tours nécessaires pour vider l'étage suivant (tours / (tours + 15))",
            "neg_1": "Réduit la durée de l'étage suivant en upgradant l'attaque",
            "pos_1": "Tolère des combats plus longs",
        },
        {
            "index": 13,
            "name": "next_survival_ratio",
            "description": "Part de l'étage suivant que les PV actuels permettent d'encaisser (compare soin vs stats)",
            "neg_1": "Ignore la marge de survie globale sur le prochain étage",
            "pos_1": "Optimise le compromis soin vs stats selon la survie réelle au prochain étage",
        },
    ],
}

_FEATURES_PLACEMENT_SCHEMA = [
    {
        "index": 14,
        "name": "range_margin_next",
        "description": "Portée du joueur - portée des monstres de l'étage suivant, / 4 (entre -1 et 1)",
        "neg_1": "Accepte d'avoir moins de portée que les monstres à venir",
        "pos_1": "Monte la portée pour tirer de plus loin que les monstres à venir",
    },
    {
        "index": 15,
        "name": "outrange_next",
        "description": "1 si la portée du joueur dépasse celle des monstres de l'étage suivant",
        "neg_1": "Ignore le palier de portée des monstres à venir",
        "pos_1": "Cherche à dépasser la portée des monstres à venir (toucher sans être touché)",
    },
    {
        "index": 16,
        "name": "move_margin_next",
        "description": "Move du joueur (base + dé moyen 3.5) - move des monstres de l'étage suivant, / 6 (entre -1 et 1)",
        "neg_1": "Accepte d'être plus lent que les monstres à venir",
        "pos_1": "Monte le move pour être plus rapide que les monstres à venir",
    },
    {
        "index": 17,
        "name": "kite_next",
        "description": "1 si portée > portée des monstres ET move moyen >= leur move (kiting possible, approximation)",
        "neg_1": "Ignore la possibilité de kiter les monstres à venir",
        "pos_1": "Construit un build qui tire puis recule hors de portée",
    },
]
if FEATURES_PLACEMENT:
    SCHEMA_METADATA["weights_reward"].extend(_FEATURES_PLACEMENT_SCHEMA)

_FEATURES_RELATIVES_SCHEMA = [
    {
        "index": 19,
        "name": "threat_margin",
        "description": "Plus petite marge entre le trajet d'un monstre et sa zone d'attaque (path - move - range en points de déplacement, / 6, entre -1 et 1)",
        "neg_1": "Se place au cœur de la zone que les monstres peuvent atteindre",
        "pos_1": "Se place hors de la zone que les monstres peuvent atteindre à leur tour",
    },
    {
        "index": 20,
        "name": "safe_kite",
        "description": "1 si un monstre est à portée de tir et ne peut pas atteindre le joueur à son tour, même en se déplaçant",
        "neg_1": "Ignore les positions de tir sans riposte possible",
        "pos_1": "Cherche à tirer depuis une case que le monstre ne peut pas atteindre",
    },
    {
        "index": 21,
        "name": "lethal_threat",
        "description": "1 si les dégâts possibles au prochain tour des monstres atteignent les PV du joueur",
        "neg_1": "Évite les positions où la riposte peut le tuer",
        "pos_1": "Accepte les positions où la riposte peut le tuer",
    },
]
if FEATURES_RELATIVES:
    SCHEMA_METADATA["weights_action"].extend(_FEATURES_RELATIVES_SCHEMA)

_FEATURES_PROCHAIN_TOUR_SCHEMA = [
    {
        "name": "hit_next_turn",
        "description": "Marge entre le move du prochain tour (move + dé moyen) et le trajet vers la case de tir la plus proche (/ 6, entre -1 et 1, -1 si aucune)",
        "neg_1": "Se place loin des cases d'où il pourrait frapper au prochain tour",
        "pos_1": "Se place pour pouvoir frapper au prochain tour",
    },
    {
        "name": "block_chance",
        "description": "Probabilité que défense + dé annule la riposte des monstres qui le menacent (1 si aucune menace)",
        "neg_1": "Accepte une riposte que la défense n'annulera pas",
        "pos_1": "Se place là où sa défense peut annuler la riposte",
    },
    {
        "name": "kills_next_turn",
        "description": "Monstres qu'il pourra tuer au prochain tour : case de tir atteignable et PV x défense <= attaque + dé moyen (/ 4)",
        "neg_1": "Ignore les monstres qu'il pourrait achever",
        "pos_1": "Se place pour achever des monstres au prochain tour",
    },
    {
        "name": "escape_tiles",
        "description": "Cases atteignables au prochain tour hors de la zone de menace des monstres (/ 8, plafonné à 1)",
        "neg_1": "Accepte de se retrouver sans repli",
        "pos_1": "Garde des cases de repli hors de portée",
    },
]
if FEATURES_PROCHAIN_TOUR:
    SCHEMA_METADATA["weights_action"].extend(_FEATURES_PROCHAIN_TOUR_SCHEMA)

if FEATURE_ETAGES_RESTANTS:
    SCHEMA_METADATA["weights_reward"].append({
        "name": "clear_time_remaining",
        "description": "Durée moyenne pour vider chaque étage restant avec l'attaque du joueur (tours / (tours + 15))",
        "neg_1": "Évite les builds trop lents pour vider les étages à venir",
        "pos_1": "Accepte de mettre longtemps à vider les étages à venir",
    })

if FEATURE_DEGATS_RESTANTS:
    SCHEMA_METADATA["weights_reward"].append({
        "name": "damage_remaining",
        "description": "Dégâts moyens par tour de chaque étage restant contre la défense du joueur (dégâts / 6)",
        "neg_1": "Évite les builds trop fragiles pour les étages à venir",
        "pos_1": "Accepte de prendre beaucoup de coups aux étages à venir",
    })

if FEATURE_SKILL_PORTEE:
    SCHEMA_METADATA["weights_reward"].append({
        "name": "skill_range_outrange",
        "description": "Chance au dé que la portée plus le dé du skill dépasse celle du prochain monstre (0 sans ce skill)",
        "neg_1": "Ne cherche pas à dépasser la portée du prochain monstre avec le skill",
        "pos_1": "Cherche à dépasser la portée du prochain monstre avec le skill",
    })

if FEATURE_SKILL:
    SCHEMA_METADATA["weights_action"].append({
        "name": "skill_available",
        "description": "1 si le skill de la classe peut encore servir (0 pour PlayerBase et Paladin, sans skill)",
        "neg_1": "Dépense le skill sans hésiter",
        "pos_1": "Garde le skill pour un moment où il rapporte plus",
    })

if FEATURES_DUO:
    SCHEMA_METADATA["weights_action"].extend([
        {
            "name": "partner_threat",
            "description": "Dégâts que le partenaire peut prendre des monstres qui peuvent l'atteindre (/ 6)",
            "neg_1": "Laisse les monstres au partenaire",
            "pos_1": "Épargne le partenaire (attire les monstres)",
        },
        {
            "name": "partner_lethal",
            "description": "1 si la riposte des monstres qui peuvent atteindre le partenaire peut le tuer",
            "neg_1": "Laisse le partenaire en danger de mort",
            "pos_1": "Évite de laisser le partenaire en danger de mort",
        },
        {
            "name": "team_lethal",
            "description": "1 si la riposte peut tuer les deux joueurs (seule vraie défaite)",
            "neg_1": "Accepte que l'équipe puisse mourir",
            "pos_1": "Évite que l'équipe puisse mourir",
        },
        {
            "name": "targeted_share",
            "description": "Monstres dont je suis le joueur le plus proche (/ 4)",
            "neg_1": "Laisse les monstres au partenaire",
            "pos_1": "Attire les monstres (tank)",
        },
        {
            "name": "shared_targets",
            "description": "Monstres à portée des deux joueurs (/ 4)",
            "neg_1": "Se répartit les monstres",
            "pos_1": "Concentre les coups sur les mêmes monstres",
        },
        {
            "name": "partner_finishers",
            "description": "Monstres à portée du partenaire qu'il tue d'un coup avec un dé moyen (/ 4)",
            "neg_1": "Achève lui-même les monstres",
            "pos_1": "Laisse au partenaire les monstres qu'il peut achever",
        },
        {
            "name": "partner_distance",
            "description": "Trajet réel jusqu'au partenaire (/ 15, plafonné à 1 ; 1 s'il est mort)",
            "neg_1": "Reste groupé avec le partenaire",
            "pos_1": "S'écarte du partenaire",
        },
        {
            "name": "alone_damage",
            "description": "Dégâts réels immédiats quand le partenaire est mort (0 sinon)",
            "neg_1": "Seul, évite les coups",
            "pos_1": "Seul, accepte les coups",
        },
        {
            "name": "alone_threat",
            "description": "Dégâts potentiels après déplacement ennemi quand le partenaire est mort (0 sinon)",
            "neg_1": "Seul, évite la menace",
            "pos_1": "Seul, accepte la menace",
        },
        {
            "name": "alone_lethal",
            "description": "Riposte mortelle quand le partenaire est mort (0 sinon) : sa mort finit la partie",
            "neg_1": "Seul, évite la riposte mortelle",
            "pos_1": "Seul, accepte la riposte mortelle",
        },
    ])
    SCHEMA_METADATA["weights_reward"].extend([
        {
            "name": "team_pierce_chance",
            "description": "Meilleure chance au dé de percer le prochain monstre entre les deux joueurs",
            "neg_1": "Ne cherche pas à ce que l'équipe perce",
            "pos_1": "Monte l'attaque surtout si le partenaire ne perce pas",
        },
        {
            "name": "team_tank_chance",
            "description": "Meilleure chance au dé d'annuler un coup du prochain monstre entre les deux joueurs",
            "neg_1": "Ne cherche pas à ce que l'équipe encaisse",
            "pos_1": "Monte la défense surtout si le partenaire n'encaisse pas",
        },
        {
            "name": "team_clear_time",
            "description": "Durée pour vider le prochain étage avec les attaques des deux joueurs (tours / (tours + 15))",
            "neg_1": "Évite les équipes lentes à vider l'étage",
            "pos_1": "Accepte une équipe lente à vider l'étage",
        },
        {
            "name": "build_similarity",
            "description": "Cosinus des stats (attaque, défense, portée, move, moyenne retirée) avec celles du partenaire",
            "neg_1": "Se spécialise à l'opposé du partenaire",
            "pos_1": "Prend le même build que le partenaire",
        },
    ])

if SANS_POIDS_INUTILES:
    SCHEMA_METADATA["weights_action"] = [
        f for f in SCHEMA_METADATA["weights_action"] if f["name"] != "level_progress"
    ]
    if PLANIFIER_DES:
        SCHEMA_METADATA["weights_dices"] = []
# Index = position dans le vecteur, recalculée car les réglages ajoutent ou retirent des features.
for _features in SCHEMA_METADATA.values():
    for _i, _feature in enumerate(_features):
        _feature["index"] = _i


def _path_cost(monster: AbcEntity, player: AbcPlayer, current_map: Map) -> float:
    """Coût de trajet réel entre un monstre et le joueur (murs contournés, mis en cache par position)."""
    return VerifManager.optimal_travel(monster.posx, monster.posy, player.posx, player.posy, current_map)


def _can_threaten(monster: AbcEntity, player: AbcPlayer, current_map: Map) -> bool:
    """Le monstre est déjà à portée, ou peut y arriver à son tour."""
    return (
        VerifManager.is_in_range(monster, player, current_map)
        or _path_cost(monster, player, current_map) <= monster.move + monster.range
    )


def _threat_attack(alive_monsters: list[AbcEntity], player: AbcPlayer, current_map: Map) -> int:
    """Somme des attaques des monstres déjà à portée ou capables d'arriver à portée à leur tour."""
    return sum(m.attack for m in alive_monsters if _can_threaten(m, player, current_map))


def _place(entity: AbcEntity, tile: tuple[int, int]) -> None:
    """
    Place l'entité sur `tile` le temps d'un calcul, en écrivant ses attributs privés pydantic.
    Le setter de posx/posy (~1,4 µs) prévient les écouteurs de l'interface : inutile pour un
    déplacement qu'on annule aussitôt, et trop lent pour chaque plateau du beam search.
    """
    private = entity.__pydantic_private__
    if private is None or "_posx" not in private:
        entity.posx, entity.posy = tile
        return
    private["_posx"], private["_posy"] = tile


def _next_turn_vector(
    player: AbcPlayer, alive_monsters: list[AbcEntity], current_map: Map, threat_attack: int
) -> list[float]:
    """
    Ce que le joueur pourra faire au prochain tour avec un dé moyen (FEATURES_PROCHAIN_TOUR).

    Chaque case est testée en y plaçant le joueur (_place), une seule fois par case : cette fonction
    est appelée pour chaque plateau du beam search.
    """
    next_move = player.move + DE_MOYEN
    next_attack = player.attack + DE_MOYEN
    costs = VerifManager.paths_from(
        player.posx, player.posy, current_map, VerifManager.occupied_tiles(player, current_map)
    )

    firing_cost = float("inf")
    killable: set[int] = set()
    escapes = 0
    player_range = player.range
    monster_tiles = [(i, m.posx, m.posy) for i, m in enumerate(alive_monsters)]
    start = (player.posx, player.posy)
    try:
        for tile, cost in costs.items():
            reachable = cost <= next_move
            in_range = []
            for i, mx, my in monster_tiles:
                dx, dy = abs(tile[0] - mx), abs(tile[1] - my)
                # même distance que la portée : 2 par pas droit, 3 par pas en diagonale
                if min(dx, dy) * 3 + abs(dx - dy) * 2 <= player_range:
                    in_range.append(i)
            if not in_range and not reachable:
                continue
            _place(player, tile)
            hits = [i for i in in_range if VerifManager.has_line_of_sight(player, alive_monsters[i], current_map)]
            if hits:
                firing_cost = min(firing_cost, cost)
            if reachable:
                killable.update(
                    i for i in hits if alive_monsters[i].hp * alive_monsters[i].defense <= next_attack
                )
                if not any(_can_threaten(m, player, current_map) for m in alive_monsters):
                    escapes += 1
    finally:
        _place(player, start)

    hit_margin = (next_move - firing_cost) / MARGE_MENACE_MAX if firing_cost != float("inf") else -1.0
    # La riposte est annulée si défense + dé > attaque cumulée (dégâts = attaque // défense)
    block = 1.0 if threat_attack == 0 else _die_chance(threat_attack - player.defense + 1)

    return [
        float(np.clip(hit_margin, -1.0, 1.0)),  # Frapper au prochain tour (portée de base)
        block,                                   # Annuler la riposte
        len(killable) / 4.0,                     # Monstres tuables au prochain tour
        min(1.0, escapes / REPLI_MAX),           # Cases de repli hors menace
    ]


def _die_chance(points_needed: int) -> float:
    """Probabilité qu'un dé à 6 faces donne au moins `points_needed`."""
    return min(1.0, max(0.0, (7 - points_needed) / 6.0))


def _level_outlook(
    player: AbcPlayer, n_monsters: int, monster: Monster
) -> tuple[float, float, float]:
    """Bilan estimé d'un étage (dégâts/tour, durée continue, marge de survie) selon les stats permanentes."""
    n = max(1, n_monsters)
    total_attack = n * monster.attack
    damage = sum(total_attack // max(1, player.defense + die) for die in range(1, 7)) / 6.0
    hits = sum((player.attack + die) // max(1, monster.defense) for die in range(1, 7)) / 6.0
    hp_left = n * monster.hp
    turns = hp_left / hits if hits > 0 else TOURS_SANS_COUP
    expected_taken = turns * damage * (n + 1) / (2 * n)
    survival = 1.0 if expected_taken <= 0 else min(1.0, max(0, player.hp) / expected_taken)
    return (
        min(1.0, damage / 6.0),
        turns / (turns + TOURS_MOITIE),
        survival,
    )


def precompute_dice_context(board: Board, max_move_total: int) -> dict[str, int | float]:
    """
    Pré-calcule une seule fois avant les permutations de dés :
    - min_cost_to_hit (coût Dijkstra minimal pour atteindre une case à portée de tir)
    - threat_attack (attaque totale des monstres qui pourront frapper le joueur)
    """
    current_map = board.current_map
    if current_map is None or board.current_map_index is None:
        raise ValueError("Aucune carte active sur le Board (current_map est None).")

    player = board.players[0]
    alive_monsters = [m for m in current_map.monsters if m.hp > 0]

    if not alive_monsters:
        return {"min_cost_to_hit": float("inf"), "threat_attack": 0}

    player_max_move = player.model_copy()
    player_max_move.move_total = max_move_total
    reachable = VerifManager.reachable_tiles(player_max_move, current_map)
    reachable[(player.posx, player.posy)] = 0

    min_cost_to_hit = float("inf")
    rng = player.range_total
    for (tx, ty), cost in reachable.items():
        if cost >= min_cost_to_hit:
            continue
        if any(_weighted_range_distance(tx, ty, m.posx, m.posy) <= rng for m in alive_monsters):
            min_cost_to_hit = cost

    return {
        "min_cost_to_hit": min_cost_to_hit,
        "threat_attack": _threat_attack(alive_monsters, player, current_map),
    }


def split_genome(w: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Découpe le génome complet en W_dices, W_action et W_reward (tailles DICE/ACTION/REWARD_VEC_SIZE)."""
    idx_action_end = DICE_VEC_SIZE + ACTION_VEC_SIZE
    return w[:DICE_VEC_SIZE], w[DICE_VEC_SIZE:idx_action_end], w[idx_action_end:]


def normalize_genome(w: np.ndarray) -> np.ndarray:
    """Normalise L2 séparément chaque sous-vecteur (w_dices, w_action, w_reward) pour supprimer l'invariance d'échelle."""
    w_dices, w_action, w_reward = split_genome(w)
    parts: list[np.ndarray] = []
    for part in (w_dices, w_action, w_reward):
        norm = float(np.linalg.norm(part))
        if norm > 1e-8:
            parts.append((part / norm).astype(np.float32))
        else:
            parts.append(part.astype(np.float32))
    return np.concatenate(parts).astype(np.float32)


def _weighted_range_distance(x1: int, y1: int, x2: int, y2: int) -> int:
    """Distance géométrique pondérée utilisée par VerifManager.is_in_range (diag=3, ortho=2)."""
    dx, dy = abs(x2 - x1), abs(y2 - y1)
    return min(dx, dy) * 3 + abs(dx - dy) * 2


def board_to_dice_vector(board: Board, context: dict[str, int | float] | None = None) -> np.ndarray:
    """
    Vecteur S_dices (6 flottants) utilisé si PLANIFIER_DES = False pendant StateAssignDice.
    """
    if board.current_map is None or board.current_map_index is None:
        raise ValueError("Aucune carte active sur le Board (current_map est None).")

    current_map = board.current_map
    player = board.players[0]
    base_monster = current_map.grid.monster

    if context is None:
        context = precompute_dice_context(board, player.move_total)

    can_reach_and_hit = 1.0 if context["min_cost_to_hit"] <= player.move_total else 0.0
    attacks_possible = (player.attack_total // max(1, base_monster.defense)) / 3.0

    threat_attack = int(context["threat_attack"])
    expected_dmg = threat_attack // max(1, player.defense_total)
    zero_dmg_shield = 1.0 if player.defense_total > threat_attack else 0.0

    return np.array([
        player.move_total / 12.0,                                       # [0] Speed totale
        player.attack_total / 12.0,                                     # [1] Attack totale
        player.defense_total / 12.0,                                    # [2] Defense totale
        attacks_possible,                                               # [3] Coups perçants possibles
        can_reach_and_hit,                                              # [4] Cible atteignable ce tour
        1.0 - min(1.0, expected_dmg / 6.0) + 0.2 * zero_dmg_shield,     # [5] Survie (menaces réelles)
    ], dtype=np.float32)


def board_to_action_vector(board: Board) -> np.ndarray:
    """
    Vecteur S_action (ACTION_VEC_SIZE flottants, selon les réglages en tête du fichier) utilisé pendant
    StatePlayer / _evaluer_apres_riposte.
    Invariances par permutation des monstres + suivi continu des PV + coût de trajet Dijkstra.
    """
    if board.current_map is None or board.current_map_index is None:
        raise ValueError("Aucune carte active sur le Board (current_map est None).")

    current_map = board.current_map
    tiles = current_map.grid.tiles
    height = len(tiles)
    width = len(tiles[0]) if height > 0 else 1
    total_levels = max(1, len(board.grids) - 1)

    player = board.players[0]
    base_monster = current_map.grid.monster

    free_neighbors = sum(
        1
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
        if 0 <= player.posy + dy < height
        and 0 <= player.posx + dx < width
        and tiles[player.posy + dy][player.posx + dx].walkable
    )

    alive_monsters = [m for m in current_map.monsters if m.hp > 0]
    incoming_attack = sum(
        m.attack
        for m in alive_monsters
        if VerifManager.is_in_range(m, player, current_map)
    )
    defense = max(1, player.defense_total)
    real_damage = incoming_attack // defense
    threat_attack = _threat_attack(alive_monsters, player, current_map)
    threat_damage = threat_attack // defense

    hp_ratio = max(0.0, player.hp) / max(1, player.max_hp)
    hp_missing_sq = (1.0 - hp_ratio) ** 2
    critical_hp = 1.0 if player.hp <= 2 else 0.0

    # 1. État du joueur en combat (10 valeurs)
    player_vec = [
        hp_ratio,                               # [0] Ratio PV continus
        hp_missing_sq,                          # [1] Déficit quadratique de PV
        critical_hp,                            # [2] Signal d'urgence vitale (hp <= 2)
        free_neighbors / 4.0,                   # [3] Dégagement / couverture murale
        player.move_total / 12.0,               # [4] Speed restante
        player.attack_total / 12.0,             # [5] Attack restante
        min(1.0, real_damage / 6.0),            # [6] Dégâts réels immédiats
        min(1.0, threat_damage / 6.0),          # [7] Dégâts potentiels après déplacement ennemi
        1.0 if incoming_attack == 0 else 0.0,   # [8] Totalement hors portée / hors vue ennemie
        # [9] Progression dans le donjon (s'annule entre les actions d'un même tour)
        *([] if SANS_POIDS_INUTILES else [board.current_map_index / total_levels]),
    ]

    # 2. Monstres agrégés (9 valeurs)
    base_monster_hp = max(1, base_monster.hp)
    if not alive_monsters:
        monsters_vec = [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        relatives_vec = [1.0, 0.0, 0.0]
        next_turn_vec = [1.0, 1.0, 0.0, 1.0]
    else:
        hp_ratios = [m.hp / base_monster_hp for m in alive_monsters]
        path_dists = [_path_cost(m, player, current_map) for m in alive_monsters]
        finite_paths = [p for p in path_dists if p != float("inf")]
        min_path = min(finite_paths) if finite_paths else DISTANCE_MAX
        geom_dists = [_weighted_range_distance(player.posx, player.posy, m.posx, m.posy) for m in alive_monsters]
        can_hits = [VerifManager.is_in_range(player, m, current_map) for m in alive_monsters]
        can_be_hits = [VerifManager.is_in_range(m, player, current_map) for m in alive_monsters]

        in_range_hps = [hp for hp, ch in zip(hp_ratios, can_hits) if ch]
        weakest_in_range = min(in_range_hps) if in_range_hps else 1.0
        has_kiting = 1.0 if any(ch and not cbh for ch, cbh in zip(can_hits, can_be_hits)) else 0.0

        monsters_vec = [
            len(alive_monsters) / 4.0,
            sum(hp_ratios) / 4.0,
            min(hp_ratios),
            weakest_in_range,
            min(1.0, min_path / DISTANCE_MAX),
            min(1.0, (sum(geom_dists) / len(geom_dists)) / DISTANCE_MAX),
            sum(1 for ch in can_hits if ch) / 4.0,
            sum(1 for cbh in can_be_hits if cbh) / 4.0,
            has_kiting,
        ]

        # 3. Menace relative aux stats des monstres (3 valeurs, FEATURES_RELATIVES)
        #    puis 4. Prochain tour (4 valeurs, FEATURES_PROCHAIN_TOUR)
        margins = [p - (m.move + m.range) for p, m in zip(path_dists, alive_monsters)]
        safe_kite = any(
            ch and not _can_threaten(m, player, current_map)
            for ch, m in zip(can_hits, alive_monsters)
        )
        relatives_vec = [
            float(np.clip(min(margins) / MARGE_MENACE_MAX, -1.0, 1.0)),  # Marge de menace
            1.0 if safe_kite else 0.0,                                     # Tir sans riposte possible
            # Riposte potentiellement mortelle, avec la défense moyenne du prochain tour (dé relancé)
            1.0 if threat_attack // (player.defense + DE_MOYEN) >= player.hp else 0.0,
        ]
        next_turn_vec = _next_turn_vector(player, alive_monsters, current_map, threat_attack)

    if not FEATURES_RELATIVES:
        relatives_vec = []
    if not FEATURES_PROCHAIN_TOUR:
        next_turn_vec = []
    # 5. Skill encore disponible (1 valeur, FEATURE_SKILL) : un joueur sans skill n'en a jamais
    has_skill = player.skill(0) is not None and player.skill_available
    skill_vec = [1.0 if has_skill else 0.0] if FEATURE_SKILL else []
    return np.array(player_vec + monsters_vec + relatives_vec + next_turn_vec + skill_vec, dtype=np.float32)


def board_to_reward_vector(board: Board) -> np.ndarray:
    """
    Vecteur S_reward (REWARD_VEC_SIZE flottants : 14, + 4 placement, + 2 étages restants, + 1 skill du Ranger) utilisé pendant StateEndLvl.
    Inclut les probabilités au dé et le bilan estimé du prochain étage (_level_outlook).
    """
    if board.current_map_index is None:
        raise ValueError("Aucune carte active sur le Board.")

    player = board.players[0]
    next_idx = min(board.current_map_index + 1, len(board.grids) - 1)
    next_grid = board.grids[next_idx]
    next_monster = next_grid.monster
    n_next_monsters = max(1, sum(1 for row in next_grid.tiles for tile in row if tile.spawn_monster))

    hp_ratio = max(0.0, player.hp) / max(1, player.max_hp)
    hp_missing_sq = (1.0 - hp_ratio) ** 2
    critical_hp = 1.0 if player.hp <= 2 else 0.0
    can_pierce_next_avg = 1.0 if (player.attack + 4) >= next_monster.defense else 0.0
    can_tank_next_avg = 1.0 if (player.defense + 4) >= next_monster.attack else 0.0

    die_pierce = _die_chance(next_monster.defense - player.attack)
    die_tank = _die_chance(next_monster.attack - player.defense + 1)
    next_dmg, next_turns, next_survival = _level_outlook(player, n_next_monsters, next_monster)

    restants = board.grids[board.current_map_index + 1:] or [next_grid]
    bilans_restants = [
        _level_outlook(player, sum(1 for row in grid.tiles for tile in row if tile.spawn_monster), grid.monster)
        for grid in restants
    ]
    etages_restants: list[float] = []
    if FEATURE_ETAGES_RESTANTS:
        etages_restants.append(sum(bilan[1] for bilan in bilans_restants) / len(bilans_restants))
    if FEATURE_DEGATS_RESTANTS:
        etages_restants.append(sum(bilan[0] for bilan in bilans_restants) / len(bilans_restants))

    skill_portee: list[float] = []
    if FEATURE_SKILL_PORTEE:
        a_le_skill = isinstance(player.skill(0), RangerAction)
        skill_portee = [_die_chance(next_monster.range - player.range + 1) if a_le_skill else 0.0]

    placement: list[float] = []
    if FEATURES_PLACEMENT:
        outrange = player.range > next_monster.range
        move_moyen = player.move + DE_MOYEN
        placement = [
            float(np.clip((player.range - next_monster.range) / 4.0, -1.0, 1.0)),  # [14]
            1.0 if outrange else 0.0,                                               # [15]
            float(np.clip((move_moyen - next_monster.move) / 6.0, -1.0, 1.0)),      # [16]
            1.0 if outrange and move_moyen >= next_monster.move else 0.0,           # [17]
        ]

    return np.array([
        hp_ratio,               # [0] Ratio PV après action
        hp_missing_sq,          # [1] Déficit quadratique de PV (0 si soin)
        critical_hp,            # [2] Urgence vitale (hp <= 2)
        player.move / 6.0,      # [3] Stat permanente Speed
        player.attack / 6.0,    # [4] Stat permanente Attack
        player.defense / 6.0,   # [5] Stat permanente Defense
        player.range / 6.0,     # [6] Stat permanente Range
        can_pierce_next_avg,    # [7] Percer l'armure du prochain étage sur un 4
        can_tank_next_avg,      # [8] Encaisser l'attaque du prochain étage sur un 4
        die_pierce,             # [9] Probabilité 1d6 de percer au prochain étage
        die_tank,               # [10] Probabilité 1d6 d'annuler un coup au prochain étage
        next_dmg,               # [11] Dégâts moyens/tour attendus au prochain étage
        next_turns,             # [12] Durée continue estimée du prochain étage
        next_survival,          # [13] Part du prochain étage encaissable avec les PV actuels
        *placement,             # [14-17] Portée et move face au prochain étage (FEATURES_PLACEMENT)
        *etages_restants,       # [18] Durée moyenne pour vider les étages restants (FEATURE_ETAGES_RESTANTS)
                                # [19] Dégâts moyens par tour des étages restants (FEATURE_DEGATS_RESTANTS)
        *skill_portee,          # [20] Chance de dépasser la portée du prochain monstre avec le skill (FEATURE_SKILL_PORTEE)
    ], dtype=np.float32)
