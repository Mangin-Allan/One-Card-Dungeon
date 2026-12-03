# Rapport d'évolution — Génération 100
**Fichier source :** `population_gen_100.json`  
**Taille de la population :** 90 individus | **Taille vecteur S :** 13 (dés) + 30 (actions)

---

## 1. Analyse Globale de la Population

| Indicateur | Valeur | Interprétation |
| :--- | :---: | :--- |
| **Meilleure Fitness** | `2376.37` | Score maximal atteint sur cette génération |
| **Fitness Moyenne** | `1297.76` | Performance globale de la population |
| **Fitness Médiane** | `1320.40` | Sépare les 50 % meilleurs des 50 % moins bons |
| **Écart-type Fitness** | `661.64` | Dispersion des performances |
| **Fitness Minimale** | `0.00` | Score le plus faible |
| **Individus au score max** | `6 / 90` | Nombre d'individus partageant la fitness maximale |
| **Diversité génétique** | `0.2321` | Écart-type moyen des poids (0 = population identique) |

### Gènes convergents (quasi-identiques dans toute la population)
Ces attributs ont été fortement sélectionnés et varient très peu d'un individu à l'autre :
_Aucun gène n'est totalement figé (écart-type < 0.02)._

---

## 2. Profil du Meilleur Individu (Rang #1)

- **Fitness :** `2376.3712`
- **Nombre total de poids :** 43

### Top 8 des facteurs les plus décisifs (valeur absolue)
- **[Action] critical_hp** : `-1.0000` (Très fort (-))
- **[Action] remaining_attack** : `-1.0000` (Très fort (-))
- **[Action] m1_alive** : `-1.0000` (Très fort (-))
- **[Action] m1_hp_ratio** : `-1.0000` (Très fort (-))
- **[Action] m1_range_dist** : `-1.0000` (Très fort (-))
- **[Dés] alive_monsters_ratio** : `-0.9728` (Très fort (-))
- **[Action] m3_alive** : `-0.9429` (Très fort (-))
- **[Dés] hp_ratio** : `-0.8459` (Très fort (-))

### Détail complet — Allocation des Dés (`weights_dices`)
| Index | Attribut | Poids | Intensité | Signification (-1) | Signification (+1) |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 0 | **level_progress**<br>_Progression dans le donjon (étage actuel / total étages)_ | `+0.5235` | Modéré (+) | Pénalise l'évaluation dans les étages avancés (contexte biaisé en fin de run) | Augmente le score de base à mesure que l'on approche du boss final |
| 1 | **hp_ratio**<br>_Ratio de PV actuels du joueur (hp / max_hp)_ | `-0.8459` | Très fort (-) | Ignore la perte de PV lors du choix des dés | Valorise fortement le maintien d'une barre de vie pleine |
| 2 | **alive_monsters_ratio**<br>_Nombre de monstres encore vivants sur l'étage (/ 3.0)_ | `-0.9728` | Très fort (-) | Considère la présence de nombreux ennemis comme un danger critique | Poids constant (ne varie pas selon l'assignation des dés) |
| 3 | **min_dijkstra_cost**<br>_Coût de déplacement réel (Dijkstra) vers le monstre le plus proche (/ 15.0)_ | `+0.7650` | Très fort (+) | Pénalise le fait d'être loin d'un monstre | Poids constant (ne varie pas selon l'assignation des dés) |
| 4 | **move_total**<br>_Statistique totale de déplacement (Move base + dé assigné / 12.0)_ | `+0.4512` | Modéré (+) | Évite de mettre des gros dés en Move (privilégie Attack ou Defense) | Priorise l'allocation d'un gros dé en Move pour la mobilité |
| 5 | **attack_total**<br>_Statistique totale d'attaque (Attack base + dé assigné / 12.0)_ | `+0.2512` | Modéré (+) | Évite de mettre des gros dés en Attack (privilégie Move ou Defense) | Priorise l'allocation d'un gros dé en Attack |
| 6 | **defense_total**<br>_Statistique totale de défense (Defense base + dé assigné / 12.0)_ | `+0.2514` | Modéré (+) | Sacrifie la Defense (met le plus petit dé en défense) | Priorise l'allocation d'un gros dé en Defense pour encaisser |
| 7 | **monster_attack**<br>_Attaque de base des monstres de l'étage (/ 8.0)_ | `-0.7701` | Très fort (-) | Poids constant sur un même tour (biais de niveau) | Poids constant sur un même tour (biais de niveau) |
| 8 | **monster_defense**<br>_Défense de base des monstres de l'étage (/ 8.0)_ | `+0.0922` | Neutre (~0) | Poids constant sur un même tour (biais de niveau) | Poids constant sur un même tour (biais de niveau) |
| 9 | **monster_range**<br>_Portée de base des monstres de l'étage (/ 10.0)_ | `+0.0692` | Neutre (~0) | Poids constant sur un même tour (biais de niveau) | Poids constant sur un même tour (biais de niveau) |
| 10 | **piercing_attacks_possible**<br>_Nombre d'attaques perçantes possibles (attack_total // monster.defense / 3.0)_ | `+0.5699` | Modéré (+) | Ignore les seuils de division entière (gaspille de l'attaque au-dessus du palier) | Cherche activement à franchir les paliers multiples de la défense ennemie |
| 11 | **can_reach_and_hit**<br>_1.0 si le joueur peut atteindre et frapper au moins un monstre ce tour (Dijkstra + Range)_ | `-0.3172` | Modéré (-) | Évite les assignations de dés permettant d'engager le combat ce tour | Alloue juste assez de Move pour entrer à portée de tir sans gaspiller le dé |
| 12 | **survival_shield_score**<br>_Score de survie face aux dégâts attendus (1 - expected_dmg/6 + 0.2 si invulnérable)_ | `+0.5763` | Modéré (+) | Ignore l'atténuation des dégâts ennemis par la défense | Alloue en priorité le dé nécessaire en Defense pour réduire ou annuler les dégâts subis |

### Détail complet — Choix des Actions (`weights_action`)
| Index | Attribut | Poids | Intensité | Signification (-1) | Signification (+1) |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 0 | **level_progress**<br>_Progression dans le donjon (étage actuel / total étages)_ | `-0.3483` | Modéré (-) | Pénalise le passage à l'étage suivant (risque de blocage / temporisation) | Encourage fortement la montée d'étage dès que la salle est vidée |
| 1 | **hp_ratio**<br>_Ratio de PV actuels du joueur (hp / max_hp)_ | `-0.8102` | Très fort (-) | En fin d'étage, préfère améliorer une stat plutôt que de récupérer des PV | En fin d'étage, privilégie le soin (RewardHpAction) pour remonter ses PV |
| 2 | **critical_hp**<br>_Signal d'urgence vitale (1.0 si hp <= 2, sinon 0.0)_ | `-1.0000` | Très fort (-) | Ignore le seuil critique de 2 PV (continue d'upgrade les stats même à 1-2 PV) | Déclenche le soin d'urgence en fin d'étage dès que les PV tombent à 2 ou moins |
| 3 | **free_neighbors**<br>_Proportion de cases adjacentes orthogonales marchables (/ 4.0)_ | `-0.5320` | Modéré (-) | Préfère se coller aux murs / coins (réduit les angles d'approche) | Préfère les cases dégagées au centre (évite de se faire bloquer dans un coin) |
| 4 | **base_move**<br>_Statistique permanente de Move (/ 6.0) — impacte RewardStatAction(move=1)_ | `-0.4398` | Modéré (-) | Refuse d'améliorer la stat permanente Move en fin d'étage | Priorise l'amélioration permanente de Move en fin d'étage |
| 5 | **base_attack**<br>_Statistique permanente d'Attack (/ 6.0) — impacte RewardStatAction(attack=1)_ | `+0.2169` | Neutre (~0) | Refuse d'améliorer la stat permanente Attack en fin d'étage | Priorise l'amélioration permanente d'Attack en fin d'étage |
| 6 | **base_defense**<br>_Statistique permanente de Defense (/ 6.0) — impacte RewardStatAction(defense=1)_ | `+0.5863` | Modéré (+) | Refuse d'améliorer la stat permanente Defense en fin d'étage | Priorise l'amélioration permanente de Defense en fin d'étage |
| 7 | **base_range**<br>_Statistique permanente de Range (/ 6.0) — impacte RewardStatAction(range=1)_ | `-0.7299` | Modéré (-) | Refuse d'améliorer la stat permanente Range en fin d'étage | Priorise l'amélioration permanente de Range en fin d'étage (favorise le kiting) |
| 8 | **remaining_move**<br>_Points de déplacement restants ce tour (move_total / 12.0)_ | `+0.1537` | Neutre (~0) | Consomme volontiers tout son mouvement pour se déplacer | Conserve ses points de mouvement (évite les déplacements inutiles) |
| 9 | **remaining_attack**<br>_Points d'attaque restants ce tour (attack_total / 12.0)_ | `-1.0000` | Très fort (-) | Dépense ses points d'attaque dès qu'une attaque est valide (encourage AttackAction) | Garde ses points d'attaque sans attaquer (inhibe AttackAction) |
| 10 | **real_incoming_damage**<br>_Dégâts réels subis à la fin du tour via LoS et portée ennemie (/ 6.0)_ | `-0.4928` | Modéré (-) | Fuit les cases exposées au tir ennemi (se met à couvert derrière les murs) | S'expose volontairement aux tirs ennemis (comportement suicidaire) |
| 11 | **is_completely_safe**<br>_1.0 si aucun monstre vivant n'a de ligne de vue et portée sur le joueur_ | `+0.1797` | Neutre (~0) | Cherche le contact direct même s'il risque de prendre des dégâts | Cherche activement à terminer son tour hors de portée / hors LoS des ennemis |
| 12 | **m1_alive**<br>_Présence d'au moins 1 monstre vivant sur l'étage (1.0 ou 0.0)_ | `-1.0000` | Très fort (-) | Incite fortement à achever le dernier monstre de la salle | Maintient les monstres en vie (contre-productif) |
| 13 | **m1_hp_ratio**<br>_Ratio de PV restants du monstre le plus proche (hp / base_hp)_ | `-1.0000` | Très fort (-) | Focus en priorité le monstre le plus proche pour faire baisser ses PV / le tuer | Évite d'endommager le monstre le plus proche |
| 14 | **m1_range_dist**<br>_Distance géométrique pondérée vers le monstre #1 (/ 15.0)_ | `-1.0000` | Très fort (-) | Se rapproche activement du monstre #1 | S'éloigne du monstre #1 (recul / kiting) |
| 15 | **m1_can_hit**<br>_1.0 si le joueur a le monstre #1 à portée et en ligne de vue_ | `+0.3614` | Modéré (+) | Évite de se placer en position de tir sur le monstre #1 | Se positionne en ligne de vue et à portée du monstre #1 |
| 16 | **m1_can_be_hit**<br>_1.0 si le monstre #1 peut riposter sur le joueur (portée + LoS)_ | `+0.3134` | Modéré (+) | Évite d'être dans la zone de menace directe du monstre #1 | Accepte d'être dans la zone de tir du monstre #1 |
| 17 | **m1_kiting_advantage**<br>_1.0 si le joueur peut toucher le monstre #1 sans pouvoir être touché en retour_ | `-0.5289` | Modéré (-) | Ignore l'avantage de portée / couverture | Recherche le spot parfait (tire sur le monstre #1 en restant hors de sa portée) |
| 18 | **m2_alive**<br>_Présence d'un 2e monstre vivant sur l'étage (1.0 ou 0.0)_ | `-0.7050` | Modéré (-) | Incite à éliminer le 2e monstre pour réduire le surnombre | Tolère la présence d'un 2e monstre |
| 19 | **m2_hp_ratio**<br>_Ratio de PV restants du 2e monstre le plus proche (hp / base_hp)_ | `-0.1108` | Neutre (~0) | Valorise le fait de blesser / affaiblir le 2e monstre | Ignore les PV du 2e monstre |
| 20 | **m2_range_dist**<br>_Distance géométrique pondérée vers le monstre #2 (/ 15.0)_ | `-0.3557` | Modéré (-) | Se rapproche du 2e monstre | Garde ses distances vis-à-vis du 2e monstre |
| 21 | **m2_can_hit**<br>_1.0 si le joueur a le monstre #2 à portée et en ligne de vue_ | `-0.0136` | Neutre (~0) | Évite de viser le monstre #2 | Se place en position de tir sur le monstre #2 |
| 22 | **m2_can_be_hit**<br>_1.0 si le monstre #2 peut toucher le joueur (portée + LoS)_ | `-0.7893` | Très fort (-) | Évite de se faire encercler / exposer au 2e monstre | Accepte l'exposition au 2e monstre |
| 23 | **m2_kiting_advantage**<br>_1.0 si le joueur peut toucher le monstre #2 sans être touché en retour_ | `+0.3891` | Modéré (+) | Ignore le kiting sur le monstre #2 | Recherche une position de tir sécurisée sur le monstre #2 |
| 24 | **m3_alive**<br>_Présence d'un 3e monstre vivant sur l'étage (1.0 ou 0.0)_ | `-0.9429` | Très fort (-) | Incite à éliminer le 3e monstre (dégraissage rapide de la salle) | Tolère la présence d'un 3e monstre |
| 25 | **m3_hp_ratio**<br>_Ratio de PV restants du 3e monstre le plus proche (hp / base_hp)_ | `-0.6635` | Modéré (-) | Valorise la réduction des PV du 3e monstre | Ignore les PV du 3e monstre |
| 26 | **m3_range_dist**<br>_Distance géométrique pondérée vers le monstre #3 (/ 15.0)_ | `+0.0997` | Neutre (~0) | Se rapproche du 3e monstre | Garde ses distances vis-à-vis du 3e monstre |
| 27 | **m3_can_hit**<br>_1.0 si le joueur a le monstre #3 à portée et en ligne de vue_ | `+0.1235` | Neutre (~0) | Évite de viser le monstre #3 | Se place en position de tir sur le monstre #3 |
| 28 | **m3_can_be_hit**<br>_1.0 si le monstre #3 peut toucher le joueur (portée + LoS)_ | `-0.3135` | Modéré (-) | Évite de s'exposer au 3e monstre | Accepte l'exposition au 3e monstre |
| 29 | **m3_kiting_advantage**<br>_1.0 si le joueur peut toucher le monstre #3 sans être touché en retour_ | `+0.2570` | Modéré (+) | Ignore le kiting sur le monstre #3 | Recherche une position de tir sécurisée sur le monstre #3 |
