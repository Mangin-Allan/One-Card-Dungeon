# Rapport d'évolution — Génération 100
**Fichier source :** `population_gen_100.json`  
**Taille de la population :** 90 individus | **Taille vecteur S :** 17 (dés) + 41 (actions)

---

## 1. Analyse Globale de la Population

| Indicateur | Valeur | Interprétation |
| :--- | :---: | :--- |
| **Meilleure Fitness** | `1198.08` | Score maximal atteint sur cette génération |
| **Fitness Moyenne** | `806.57` | Performance globale de la population |
| **Fitness Médiane** | `800.90` | Sépare les 50 % meilleurs des 50 % moins bons |
| **Écart-type Fitness** | `216.03` | Dispersion des performances |
| **Fitness Minimale** | `24.35` | Score le plus faible |
| **Individus au score max** | `1 / 90` | Nombre d'individus partageant la fitness maximale |
| **Diversité génétique** | `0.3429` | Écart-type moyen des poids (0 = population identique) |

### Gènes convergents (quasi-identiques dans toute la population)
Ces attributs ont été fortement sélectionnés et varient très peu d'un individu à l'autre :
_Aucun gène n'est totalement figé (écart-type < 0.02)._

---

## 2. Profil du Meilleur Individu (Rang #1)

- **Fitness :** `1198.0826`
- **Nombre total de poids :** 58

### Top 8 des facteurs les plus décisifs (valeur absolue)
- **[Dés] defense_total** : `+1.0000` (Très fort (+))
- **[Dés] survival_shield_score** : `+1.0000` (Très fort (+))
- **[Action] level_progress** : `-1.0000` (Très fort (-))
- **[Action] base_move** : `+1.0000` (Très fort (+))
- **[Action] base_attack** : `+1.0000` (Très fort (+))
- **[Action] m3_alive** : `-1.0000` (Très fort (-))
- **[Dés] low_hp_x_defense** : `-0.9706` (Très fort (-))
- **[Action] real_incoming_damage** : `-0.9657` (Très fort (-))

### Détail complet — Allocation des Dés (`weights_dices`)
| Index | Attribut | Poids | Intensité | Signification (-1) | Signification (+1) |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 0 | **level_progress**<br>_Progression dans le donjon (étage / total)_ | `-0.7362` | Modéré (-) | Constant pendant le choix des dés | Constant pendant le choix des dés |
| 1 | **hp_ratio**<br>_PV actuels / PV max_ | `+0.3064` | Modéré (+) | Constant pendant le choix des dés | Constant pendant le choix des dés |
| 2 | **alive_monsters_ratio**<br>_Monstres vivants / 4_ | `+0.5625` | Modéré (+) | Constant pendant le choix des dés | Constant pendant le choix des dés |
| 3 | **min_travel_cost**<br>_Coût de trajet réel (Dijkstra) vers le monstre le plus proche / 15_ | `+0.1519` | Neutre (~0) | Constant pendant le choix des dés | Constant pendant le choix des dés |
| 4 | **move_total**<br>_Move de base + dé assigné / 12_ | `-0.1883` | Neutre (~0) | Évite les gros dés en Move | Met les gros dés en Move |
| 5 | **attack_total**<br>_Attack de base + dé assigné / 12_ | `-0.6923` | Modéré (-) | Évite les gros dés en Attack | Met les gros dés en Attack |
| 6 | **defense_total**<br>_Defense de base + dé assigné / 12_ | `+1.0000` | Très fort (+) | Sacrifie la Defense | Met les gros dés en Defense |
| 7 | **monster_attack**<br>_Attaque des monstres de l'étage / 8_ | `+0.8939` | Très fort (+) | Constant pendant le choix des dés | Constant pendant le choix des dés |
| 8 | **monster_defense**<br>_Défense des monstres de l'étage / 8_ | `-0.6671` | Modéré (-) | Constant pendant le choix des dés | Constant pendant le choix des dés |
| 9 | **monster_range**<br>_Portée des monstres de l'étage / 10_ | `-0.6586` | Modéré (-) | Constant pendant le choix des dés | Constant pendant le choix des dés |
| 10 | **useful_hits**<br>_Coups possibles ce tour (attack_total // défense), plafonnés aux PV restants, / 3_ | `+0.6903` | Modéré (+) | Ignore les paliers de défense | Cherche à franchir les paliers de défense ennemie |
| 11 | **can_reach_and_hit**<br>_1 si une case à portée de tir d'un monstre est atteignable ce tour_ | `-0.4197` | Modéré (-) | Évite d'engager le combat | Met juste assez de Move pour arriver à portée |
| 12 | **survival_shield_score**<br>_Survie face aux monstres menaçants : 1 - dégâts attendus / 6 (+0.2 si 0 dégât)_ | `+1.0000` | Très fort (+) | Ignore les dégâts à venir | Met le dé nécessaire en Defense pour réduire les dégâts |
| 13 | **can_reach_and_damage**<br>_1 si une cible est atteignable ET attack_total >= sa défense_ | `+0.1936` | Neutre (~0) | Évite de pouvoir frapper ce tour | Cherche l'assignation qui permet de frapper ce tour |
| 14 | **low_hp_x_defense**<br>_(1 - PV ratio) x defense_total / 12_ | `-0.9706` | Très fort (-) | Moins de défense quand les PV baissent | Plus de défense quand les PV baissent |
| 15 | **far_x_move**<br>_Distance au monstre / 15 x move_total / 12_ | `+0.6740` | Modéré (+) | Moins de Move quand le monstre est loin | Plus de Move quand le monstre est loin |
| 16 | **reach_x_attack**<br>_can_reach_and_hit x attack_total / 12_ | `+0.1511` | Neutre (~0) | Moins d'attaque quand une cible est à portée | Plus d'attaque quand une cible est à portée |

### Détail complet — Choix des Actions (`weights_action`)
| Index | Attribut | Poids | Intensité | Signification (-1) | Signification (+1) |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 0 | **level_progress**<br>_Progression dans le donjon (étage / total)_ | `-1.0000` | Très fort (-) | Pénalise la montée d'étage | Encourage la montée d'étage |
| 1 | **hp_ratio**<br>_PV actuels / PV max_ | `+0.7800` | Très fort (+) | Préfère les stats au soin en fin d'étage | Préfère le soin en fin d'étage |
| 2 | **critical_hp**<br>_1 si PV <= 2_ | `-0.7008` | Modéré (-) | Ignore l'urgence vitale | Soigne en urgence à 2 PV ou moins |
| 3 | **free_neighbors**<br>_Cases orthogonales voisines marchables / 4_ | `-0.5910` | Modéré (-) | Se colle aux murs | Reste sur les cases dégagées |
| 4 | **base_move**<br>_Move permanent / 6_ | `+1.0000` | Très fort (+) | N'améliore pas Move | Améliore Move en fin d'étage |
| 5 | **base_attack**<br>_Attack permanente / 6_ | `+1.0000` | Très fort (+) | N'améliore pas Attack | Améliore Attack en fin d'étage |
| 6 | **base_defense**<br>_Defense permanente / 6_ | `-0.9214` | Très fort (-) | N'améliore pas Defense | Améliore Defense en fin d'étage |
| 7 | **base_range**<br>_Range permanente / 6_ | `-0.5489` | Modéré (-) | N'améliore pas Range | Améliore Range en fin d'étage |
| 8 | **remaining_move**<br>_Move restant ce tour / 12_ | `-0.1321` | Neutre (~0) | Dépense son mouvement | Garde son mouvement |
| 9 | **remaining_attack**<br>_Attack restante ce tour / 12_ | `-0.5163` | Modéré (-) | Dépense son attaque | Garde son attaque |
| 10 | **real_incoming_damage**<br>_Dégâts des monstres déjà à portée et en vue / 6_ | `-0.9657` | Très fort (-) | Se met à couvert | S'expose aux tirs |
| 11 | **is_completely_safe**<br>_1 si aucun monstre n'a portée et vue sur le joueur_ | `+0.1536` | Neutre (~0) | Cherche le contact | Termine son tour hors de portée |
| 12 | **hits_left**<br>_Coups encore possibles ce tour (attack_total // défense) / 3_ | `-0.6667` | Modéré (-) | Utilise ses coups | Garde ses coups (inhibe l'attaque) |
| 13 | **threat_next_turn**<br>_Dégâts des monstres qui pourront frapper après leur déplacement / 6_ | `-0.6975` | Modéré (-) | Fuit les monstres qui vont arriver | Attend les monstres |
| 14 | **hit_chance**<br>_Chance qu'un dé permette de toucher le monstre de l'étage (attack + dé >= défense)_ | `+0.8036` | Très fort (+) | Néglige l'attaque face aux monstres solides | Monte l'attaque face aux monstres solides |
| 15 | **block_chance**<br>_Chance qu'un dé annule l'attaque d'un monstre (defense + dé > attaque)_ | `-0.2203` | Neutre (~0) | Néglige la défense face aux monstres forts | Monte la défense face aux monstres forts |
| 16 | **monsters_hp_left**<br>_PV restants de tous les monstres / 10 (coups encore à donner)_ | `-0.2733` | Modéré (-) | Cherche à vider la salle | Laisse les monstres en vie |
| 17 | **m1_alive**<br>_1 si le monstre #1 (par distance réelle) est vivant_ | `+0.7308` | Modéré (+) | Incite à éliminer le monstre #1 | Tolère le monstre #1 |
| 18 | **m1_hits_left**<br>_PV restants du monstre #1 / 5 (coups à donner)_ | `-0.6176` | Modéré (-) | Focus le monstre #1 | Évite d'endommager le monstre #1 |
| 19 | **m1_path_dist**<br>_Coût de trajet réel (murs contournés) vers le monstre #1 / 15_ | `-0.4984` | Modéré (-) | Se rapproche du monstre #1 | S'éloigne du monstre #1 |
| 20 | **m1_can_hit**<br>_1 si le joueur a le monstre #1 à portée et en vue_ | `+0.0886` | Neutre (~0) | Évite de viser le monstre #1 | Se place en position de tir sur le monstre #1 |
| 21 | **m1_can_be_hit**<br>_1 si le monstre #1 a le joueur à portée et en vue_ | `+0.1980` | Neutre (~0) | Évite la zone du monstre #1 | Accepte la zone du monstre #1 |
| 22 | **m1_kiting_advantage**<br>_1 si le joueur touche le monstre #1 sans être touché_ | `-0.9605` | Très fort (-) | Ignore le kiting sur le monstre #1 | Cherche à tirer hors de portée du monstre #1 |
| 23 | **m2_alive**<br>_1 si le monstre #2 (par distance réelle) est vivant_ | `-0.9382` | Très fort (-) | Incite à éliminer le monstre #2 | Tolère le monstre #2 |
| 24 | **m2_hits_left**<br>_PV restants du monstre #2 / 5 (coups à donner)_ | `-0.5127` | Modéré (-) | Focus le monstre #2 | Évite d'endommager le monstre #2 |
| 25 | **m2_path_dist**<br>_Coût de trajet réel (murs contournés) vers le monstre #2 / 15_ | `-0.5553` | Modéré (-) | Se rapproche du monstre #2 | S'éloigne du monstre #2 |
| 26 | **m2_can_hit**<br>_1 si le joueur a le monstre #2 à portée et en vue_ | `-0.7702` | Très fort (-) | Évite de viser le monstre #2 | Se place en position de tir sur le monstre #2 |
| 27 | **m2_can_be_hit**<br>_1 si le monstre #2 a le joueur à portée et en vue_ | `-0.2971` | Modéré (-) | Évite la zone du monstre #2 | Accepte la zone du monstre #2 |
| 28 | **m2_kiting_advantage**<br>_1 si le joueur touche le monstre #2 sans être touché_ | `+0.5713` | Modéré (+) | Ignore le kiting sur le monstre #2 | Cherche à tirer hors de portée du monstre #2 |
| 29 | **m3_alive**<br>_1 si le monstre #3 (par distance réelle) est vivant_ | `-1.0000` | Très fort (-) | Incite à éliminer le monstre #3 | Tolère le monstre #3 |
| 30 | **m3_hits_left**<br>_PV restants du monstre #3 / 5 (coups à donner)_ | `+0.6495` | Modéré (+) | Focus le monstre #3 | Évite d'endommager le monstre #3 |
| 31 | **m3_path_dist**<br>_Coût de trajet réel (murs contournés) vers le monstre #3 / 15_ | `+0.5936` | Modéré (+) | Se rapproche du monstre #3 | S'éloigne du monstre #3 |
| 32 | **m3_can_hit**<br>_1 si le joueur a le monstre #3 à portée et en vue_ | `+0.8345` | Très fort (+) | Évite de viser le monstre #3 | Se place en position de tir sur le monstre #3 |
| 33 | **m3_can_be_hit**<br>_1 si le monstre #3 a le joueur à portée et en vue_ | `-0.0458` | Neutre (~0) | Évite la zone du monstre #3 | Accepte la zone du monstre #3 |
| 34 | **m3_kiting_advantage**<br>_1 si le joueur touche le monstre #3 sans être touché_ | `+0.2969` | Modéré (+) | Ignore le kiting sur le monstre #3 | Cherche à tirer hors de portée du monstre #3 |
| 35 | **m4_alive**<br>_1 si le monstre #4 (par distance réelle) est vivant_ | `+0.2314` | Neutre (~0) | Incite à éliminer le monstre #4 | Tolère le monstre #4 |
| 36 | **m4_hits_left**<br>_PV restants du monstre #4 / 5 (coups à donner)_ | `-0.4053` | Modéré (-) | Focus le monstre #4 | Évite d'endommager le monstre #4 |
| 37 | **m4_path_dist**<br>_Coût de trajet réel (murs contournés) vers le monstre #4 / 15_ | `-0.0815` | Neutre (~0) | Se rapproche du monstre #4 | S'éloigne du monstre #4 |
| 38 | **m4_can_hit**<br>_1 si le joueur a le monstre #4 à portée et en vue_ | `+0.6374` | Modéré (+) | Évite de viser le monstre #4 | Se place en position de tir sur le monstre #4 |
| 39 | **m4_can_be_hit**<br>_1 si le monstre #4 a le joueur à portée et en vue_ | `+0.5925` | Modéré (+) | Évite la zone du monstre #4 | Accepte la zone du monstre #4 |
| 40 | **m4_kiting_advantage**<br>_1 si le joueur touche le monstre #4 sans être touché_ | `+0.0915` | Neutre (~0) | Ignore le kiting sur le monstre #4 | Cherche à tirer hors de portée du monstre #4 |
