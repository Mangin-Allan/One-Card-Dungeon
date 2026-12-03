# Rapport Technique : Évolution vers l'Architecture Compacte ($S_{dices} \in \mathbb{R}^{14}$, $S_{action} \in \mathbb{R}^{34}$) et Analyse des Performances

## 1. Contexte et Objectif
Suite aux premiers résultats prometteurs de l'architecture duale à 52 poids (`fitness = 584.58`), une phase d'affinage de la représentation d'état et de la recherche d'actions a été conduite (`convertor_7.py`). L'objectif était double :
1. **Éliminer les redondances et le bruit dimensionnel** dans les vecteurs d'observation afin d'accélérer la convergence génétique.
2. **Permettre la planification multi-coups** au sein d'un même tour (*Beam Search*) pour dépasser le plafond des étages intermédiaires et franchir le cap des `1000` points de fitness.

---

## 2. Évolution des Choix Architecturaux ($52 \rightarrow 48$ poids)

La refonte opérée dans `convertor_7.py` réduit la taille globale du chromosome à **48 flottants** (`DICE_VEC_SIZE = 14`, `ACTION_VEC_SIZE = 34`) tout en augmentant la richesse sémantique des descripteurs conservés.

### 2.1. Raffinement du vecteur d'attribution des dés (`S_dices` — 14 flottants)
Bien que la dimension reste fixée à 14 paramètres, le contenu sémantique a été recalibré pour intégrer la géométrie complète des affrontements :
* **Ajout de la portée ennemie (`base_monster.range / 6.0`, index `[10]`) :** L'architecture précédente n'exposait que l'attaque et la défense du monstre de l'étage. L'ajout de `range` permet à l'agent d'anticiper les ennemis attaquant à distance et d'ajuster sa défense ou sa mobilité dès la phase de dés.
* **Remplacement des seuils binaires redondants par des métriques continues :**
  * `is_pierceable` (index `[11]`) mesure directement la proportion d'ennemis vivants dont l'armure est percée (`sum(attack_total >= m.defense) / 4.0`), offrant un gradient plus fin qu'un simple indicateur booléen global.
  * `can_reach` (index `[12]`) évalue la **portée effective combinée** (`max_steps + player.range_total`, où `max_steps = move_total // 2`). L'agent sait désormais exactement si une combinaison *(Mouvement + Portée)* lui permet d'engager la cible la plus proche dès ce tour.

### 2.2. Compression et restructuration de `S_action` ($38 \rightarrow 34$ flottants)
La réduction de 4 paramètres sur le vecteur d'action repose sur trois arbitrages majeurs :

| Modification | Justification technique et stratégique |
| :--- | :--- |
| **Compression des slots monstres ($7 \rightarrow 6$ features/slot)** | Suppression de la distance normalisée explicite au profit des coordonnées relatives signées $(\Delta x / \max_x, \Delta y / \max_y)$ et des deux booléens tactiques (`can_hit_monster`, `monster_can_hit_me`). Cela économise 4 gènes tout en conservant l'information directionnelle nécessaire au contournement d'obstacles. |
| **Réintroduction contrôlée de `move_total` et `attack_total` (`[7]`, `[8]`)** | Rendue indispensable par l'introduction du **Beam Search** durant `StatePlayer` : pour comparer des séquences d'actions de profondeurs différentes, l'évaluateur doit connaître l'énergie restante dans le tour. Contrairement à l'architecture initiale (v1), la séparation avec `W_dices` empêche désormais ces poids négatifs de saboter l'attribution des dés. |
| **Ajout du danger immédiat (`potential_damage / max_hp`, `[9]`)** | Agrège en un seul scalaire normalisé les dégâts nets que l'agent subira (`sum(max(0, m.attack - player.defense_total))`) s'il termine son tour à sa position actuelle, offrant un signal de survie direct sans calcul complexe. |

---

## 3. Résultats Expérimentaux et Validation (`best_genome_3.json`)

### 3.1. Bond de performance dès la Génération 21
L'évaluation du meilleur individu issu de cette architecture (`best_genome_3.json`) démontre une accélération spectaculaire de l'apprentissage :
* **Score record atteint :** **`1091.53`** dès la **génération 21** (contre `537.53` à la génération 74 pour la v1, et `584.58` à la génération 42 pour la v2).
* **Franchissement des paliers :** Avec une valorisation de `250` points par étage complété, ce score valide le franchissement régulier des **4 premiers niveaux** (soit plus de `1000` points de progression) et l'engagement du niveau 5.

### 3.2. Stratégie émergente identifiée par l'analyse des poids
L'inspection des 48 poids optimisés révèle que l'algorithme génétique a convergé vers une **stratégie cohérente de « Tank mobile à courte portée (Brawler) »** :

1. **Spécialisation des dés (`W_dices`) :**
   * **Sacrifice total de la portée sur les dés (`range_total = -0.997`) :** L'IA alloue systématiquement son plus faible dé à la portée.
   * **Priorisation du perce-armure (`is_pierceable = +0.848`) et de la mobilité/survie (`move_total = +0.791`, `defense_total = +0.689`) :** Elle calibre son attaque juste au-dessus de l'armure ennemie et investit le reste dans le déplacement au contact et l'encaissement.
2. **Exécution tactique et gestion des améliorations (`W_action`) :**
   * **Consommation intégrale du budget d'action (`attack_total = -0.906`, `move_total = -0.598`) :** Grâce à l'isolation des deux cerveaux, l'IA utilise pleinement ses points d'action à chaque tour sans pénaliser son tirage suivant.
   * **Compensation par les améliorations permanentes (`StateEndLvl`) :** En fin d'étage, l'agent investit dans l'**attaque permanente (`+0.678`)** et la **portée permanente (`+0.456`)**, tout en délaissant le mouvement permanent (`-0.635`). Il compense ainsi structurellement son sacrifice de portée sur les dés.
   * **Focus offensif séquentiel :** Les poids fortement négatifs attribués à la présence des monstres les plus proches (`slot_1 = -0.721`, `slot_2 = -1.000`) et aux PV du monstre n°1 (`-0.708`) traduisent une stratégie d'élimination rapide cible par cible, couplée à un positionnement près des murs (`free_neighbors = -0.692`) pour limiter l'encerclement.

---

## 4. Synthèse Comparative des Trois Itérations

| Critère | Modèle v1 (Monolithique) | Modèle v2 (Dual Initial) | Modèle v3 (`convertor_7.py`) |
| :--- | :---: | :---: | :---: |
| **Architecture** | Vecteur unique ($41$) | Dual ($14 + 38 = 52$) | Dual compact + Beam Search ($14 + 34 = 48$) |
| **Biais dés / actions** | Fort (auto-sabotage) | Éliminé | Éliminé (énergie réintroduite sur `W_action` seul) |
| **Conscience spatiale** | Distance brute | Distance + Seuils binaires | Portée effective (`reach`), $\Delta x/\Delta y$, dégâts nets |
| **Meilleure Fitness** | `537.53` (Gen 74) | `584.58` (Gen 42) | **`1091.53` (Gen 21)** |
| **Progression atteinte** | Blocage Niveau 3 | Accès Niveau 4 | **Validation Niveau 4 / Accès Niveau 5** |

---

## 5. Perspectives et Axes d'Amélioration
Bien que l'agent franchisse désormais aisément les quatre premiers niveaux, l'analyse des poids met en lumière deux pistes pour viser la victoire complète du donjon (Niveau 6 / Boss) :
* **Exploitation de la capacité spéciale :** Aucune feature de `convertor_7.py` n'expose actuellement l'état ou le coût de la compétence de classe du personnage, privant l'IA d'un levier tactique majeur sur les étages finaux.
* **Généralisation multi-classes / multi-cartes :** Valider si le génome `best_genome_3.json` conserve sa robustesse sur d'autres profils de héros ou si une normalisation relative supplémentaire (ex. ratio `attack_total / base_monster.defense` plutôt que des différences brutes) améliore encore la transférabilité.
```

Ce rapport reprend exactement la structure, la rigueur et le vocabulaire de ton document précédent, tout en reliant précisément les choix de `convertor_7.py` aux résultats observés dans `best_genome_3.json`.