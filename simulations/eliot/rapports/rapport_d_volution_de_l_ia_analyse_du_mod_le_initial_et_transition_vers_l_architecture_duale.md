# Rapport Technique : Optimisation de l'Algorithme Génétique pour *One Card Dungeon*

## 1. Contexte et Objectif
L'objectif de cette étude est d'entraîner un agent autonome capable de terminer une partie en solo de *One Card Dungeon* (`DifficultyMapMedium.json`) en utilisant un **algorithme génétique pur** (sans hybridation par réseau de neurones profond ou apprentissage par renforcement classique).

L'agent évalue chaque état futur potentiel $S$ du plateau à l'aide d'un produit scalaire linéaire $W \cdot S$, où le chromosome $W$ représente l'ensemble des poids optimisés par sélection naturelle, croisement uniforme et mutation gaussienne.

---

## 2. Bilan de la Première Architecture ($S \in \mathbb{R}^{41}$)

### 2.1. Conception du vecteur d'état initial
La première itération reposait sur un **vecteur unique de 41 variables** (`GENOME_SIZE = 41`) utilisé indifféremment pour toutes les phases de décision du tour (attribution des dés, déplacements, attaques et récompenses de fin d'étage) :
* **Variables du joueur (13 valeurs) :** Progression d'étage, ratio de points de vie, mobilité locale (`free_neighbors`), statistiques permanentes (`move`, `attack`, `defense`, `range`), statistiques effectives du tour (`move_total`, `attack_total`, `defense_total`, `range_total`), disponibilité de la compétence spéciale et nombre de monstres vivants.
* **Variables des monstres (28 valeurs) :** 4 emplacements (*slots*) triés par distance de Manhattan croissante, contenant chacun 7 indicateurs (présence, ratio de PV, position relative $\Delta x, \Delta y$, distance normalisée, capacité d'attaque immédiate et risque de riposte).

### 2.2. Résultats expérimentaux et observation d'un plateau
L'entraînement a été mené sur 100 générations avec une population de 60 individus évalués sur 15 parties chacun :
* **Phase de croissance rapide (Générations 1 à 16) :** La fitness moyenne de la population est passée de `4.28` à `356.79`, démontrant que l'algorithme a rapidement assimilé les mécaniques de base (survie et élimination des premiers ennemis).
* **Stagnation au Niveau 3 (Générations 22 à 100) :** Le score maximum a plafonné à **`537.53`** (atteint à la génération 74). Avec une récompense de `250` points par étage franchi, ce score indique que l'IA valide systématiquement les niveaux 1 et 2 (`500` points), mais **échoue quasi systématiquement au niveau 3**.

### 2.3. Diagnostic des biais structurels
L'inspection des 41 poids du meilleur génome (`best_genome.json`) a mis en évidence trois causes profondes expliquant ce blocage :

1. **Le biais de consommation des ressources (`move_total = -0.94`, `attack_total = -0.43`) :**
   * *Mécanisme :* Dans `ocd-lib`, exécuter un déplacement (`MoveAction`) ou une attaque (`AttackAction`) décrémente respectivement `move_total` et `attack_total`. Pour que l'action « agir » obtienne un meilleur score que « rester sur place », l'évolution a attribué des poids fortement négatifs à ces deux compteurs.
   * *Conséquence :* Comme le même vecteur $W$ servait aussi à choisir la répartition des dés en début de tour (`StateAssignDice`), l'IA **sabotait volontairement son attribution** en plaçant ses plus petits dés sur le mouvement et l'attaque (pour minimiser la pénalité) et ses plus gros dés sur la défense (`+0.19`). Au niveau 3, où les monstres possèdent une armure plus élevée, l'IA ne parvenait plus à franchir le seuil `attack_total >= monster.defense`.
2. **Myopie face aux caractéristiques des monstres de l'étage :**
   * Le vecteur de 41 variables n'exposait ni la défense ni l'attaque de base du monstre de la carte (`grid.monster.defense` et `grid.monster.attack`). L'agent était donc aveugle au seuil d'attaque minimal requis pour blesser les ennemis de la salle courante.
3. **Bruit stochastique et plafond de transitions global :**
   * Le renouvellement aléatoire des graines (`seeds`) à chaque génération introduisait une variance importante dans la sélection, tandis qu'une limite globale de 800 transitions pénalisait les stratégies prudentes lors des étages avancés.

---

## 3. Choix Architecturaux du Nouveau Modèle ($S_{dices} \in \mathbb{R}^{14}$ et $S_{action} \in \mathbb{R}^{38}$)

Pour lever ces verrous sans complexifier le moteur de décision linéaire, une refonte complète de la représentation a été opérée autour d'un **génome dual de 52 poids** (`GENOME_SIZE = 52`), couplé à un entraînement distribué sur cluster SSH.

### 3.1. Séparation des cerveaux : `W_dices` vs `W_action`
Plutôt que d'imposer un compromis impossible à un vecteur unique, le génome a été scindé en deux sous-vecteurs spécialisés évaluant deux espaces d'état distincts :

| Sous-vecteur | Taille | Phase de jeu concernée | Rôle décisionnel |
| :--- | :---: | :--- | :--- |
| **`W_dices`** (`w[:14]`) | 14 | `StateAssignDice` | Choisir la permutation optimale des 3 dés entre Mouvement, Attaque et Défense. |
| **`W_action`** (`w[14:]`) | 38 | `StatePlayer`, `StateEndLvl` | Choisir les déplacements, les cibles d'attaque et les améliorations de fin d'étage. |

### 3.2. Justification des nouvelles variables de `S_dices` (14 flottants)
Ce vecteur décrit uniquement le **potentiel tactique du tour à venir** résultant d'une attribution de dés :
* **Conservation des statistiques totales (`move_total`, `attack_total`, `defense_total`, `range_total`) :** Dans cette phase isolée, ces variables ne sont plus consommées ; l'algorithme peut librement leur associer des poids positifs adaptés à la situation.
* **Intégration du profil ennemi (`base_monster.attack / 6.0` et `base_monster.defense / 6.0`) :** Permet à l'agent de moduler sa répartition selon la dangerosité de l'étage.
* **Indicateurs de seuils critiques :**
  * `can_pierce_defense` (`1.0` si `attack_total >= base_monster.defense`) : crée un signal binaire fort incitant l'IA à allouer un dé suffisant en attaque pour percer l'armure ennemie.
  * `nb_pierceable` et `can_reach_and_hit` : valorisent les combinaisons permettant à la fois d'atteindre et de blesser un monstre dès le tour courant.
  * `defense_vs_monster` (`(defense_total - base_monster.attack) / 6.0`) : mesure l'excédent défensif permettant d'absorber la riposte.

### 3.3. Justification du nettoyage de `S_action` (38 flottants)
Pour l'exécution du tour et les récompenses de fin de niveau :
* **Suppression de `move_total` et `attack_total` :** Les actions légales étant déjà filtrées par `VerifManager`, l'agent n'a plus besoin de connaître le reliquat de ses jauges. L'élimination de ces deux variables supprime intégralement le biais de pénalisation des actions.
* **Ajout d'un indicateur d'opportunité (`attackable_now`) :** Remplace `attack_total` en indiquant le nombre de monstres encore attaquables immédiatement, incitant l'IA à se positionner à portée de tir tout en conservant sa capacité offensive.

### 3.4. Stabilisation et Passage à l'Échelle
* **Plafond de tours par étage (`MAX_TOURS_PAR_ETAGE = 35`) :** Remplace la limite globale de transitions, évitant d'interrompre prématurément une partie bien engagée aux étages 3 et 4.
* **Graines d'évaluation fixes (`seeds_fixes`) :** L'évaluation sur un jeu constant de 20 parties élimine le bruit entre générations et garantit que toute hausse du score reflète un réel gain stratégique.
* **Premiers résultats observés :** Dès la 42ᵉ génération de ce nouveau modèle, le record a franchi le plafond précédent pour atteindre **`584.58`** (avec une moyenne de population dépassant `510`), confirmant le franchissement régulier du niveau 3 et l'accès au niveau 4.