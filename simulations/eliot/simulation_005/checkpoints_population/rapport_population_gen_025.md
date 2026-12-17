# Rapport d'évolution — Génération 25
**Fichier source :** `population_gen_025.json`  
**Taille de la population :** 90 individus | **Taille vecteur S :** 6 (dés) + 17 (actions)

---

## 1. Analyse Globale de la Population

| Indicateur | Valeur | Interprétation |
| :--- | :---: | :--- |
| **Meilleure Fitness** | `1505.66` | Score maximal atteint sur cette génération |
| **Fitness Moyenne** | `579.83` | Performance globale de la population |
| **Fitness Médiane** | `541.17` | Sépare les 50 % meilleurs des 50 % moins bons |
| **Écart-type Fitness** | `341.23` | Dispersion des performances |
| **Fitness Minimale** | `0.00` | Score le plus faible |
| **Individus au score max** | `1 / 90` | Nombre d'individus partageant la fitness maximale |
| **Diversité génétique** | `0.1986` | Écart-type moyen des poids (0 = population identique) |

### Gènes convergents (quasi-identiques dans toute la population)
Ces attributs ont été fortement sélectionnés et varient très peu d'un individu à l'autre :
_Aucun gène n'est totalement figé (écart-type < 0.02)._

---

## 2. Profil du Meilleur Individu (Rang #1)

- **Fitness :** `1505.6645`
- **Nombre total de poids :** 32

### Top 8 des facteurs les plus décisifs (valeur absolue)
- **[Dés] survival_shield_score** : `+0.6824` (Modéré (+))
- **[Dés] piercing_attacks_possible** : `+0.6070` (Modéré (+))
- **[Action] hp_ratio** : `+0.5782` (Modéré (+))
- **[Action] sum_monsters_hp_ratio** : `-0.4705` (Modéré (-))
- **[Dés] attack_total** : `-0.3766` (Modéré (-))
- **[Action] remaining_attack** : `-0.3384` (Modéré (-))
- **[Action] free_neighbors** : `-0.2968` (Modéré (-))
- **[Action] real_incoming_damage** : `-0.2445` (Neutre (~0))

### Détail complet — Allocation des Dés (`weights_dices`)
| Index | Attribut | Poids | Intensité | Signification (-1) | Signification (+1) |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 0 | **move_total**<br>_Statistique totale de déplacement (Move base + dé assigné / 12.0)_ | `-0.0799` | Neutre (~0) | Évite de mettre des gros dés en Move (privilégie Attack ou Defense) | Priorise l'allocation d'un gros dé en Move pour la mobilité |
| 1 | **attack_total**<br>_Statistique totale d'attaque (Attack base + dé assigné / 12.0)_ | `-0.3766` | Modéré (-) | Évite de mettre des gros dés en Attack (privilégie Move ou Defense) | Priorise l'allocation d'un gros dé en Attack |
| 2 | **defense_total**<br>_Statistique totale de défense (Defense base + dé assigné / 12.0)_ | `-0.0862` | Neutre (~0) | Sacrifie la Defense (met le plus petit dé en défense) | Priorise l'allocation d'un gros dé en Defense pour encaisser |
| 3 | **piercing_attacks_possible**<br>_Nombre d'attaques perçantes possibles (attack_total // monster.defense / 3.0)_ | `+0.6070` | Modéré (+) | Ignore les seuils de division entière (gaspille de l'attaque au-dessus du palier) | Cherche activement à franchir les paliers multiples de la défense ennemie |
| 4 | **can_reach_and_hit**<br>_1.0 si le joueur peut atteindre et frapper au moins un monstre ce tour (Dijkstra + Range)_ | `+0.1013` | Neutre (~0) | Évite les assignations de dés permettant d'engager le combat ce tour | Alloue juste assez de Move pour entrer à portée de tir sans gaspiller le dé |
| 5 | **survival_shield_score**<br>_Score de survie face aux dégâts attendus (1 - expected_dmg/6 + 0.2 si invulnérable)_ | `+0.6824` | Modéré (+) | Ignore l'atténuation des dégâts ennemis par la défense | Alloue en priorité le dé nécessaire en Defense pour réduire ou annuler les dégâts subis |

### Détail complet — Choix des Actions (`weights_action`)
| Index | Attribut | Poids | Intensité | Signification (-1) | Signification (+1) |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 0 | **hp_ratio**<br>_Ratio de PV actuels du joueur (hp / max_hp)_ | `+0.5782` | Modéré (+) | Néglige la perte de PV après riposte | Préserve chaque PV après la riposte ennemie (indispensable pour _evaluer_apres_riposte) |
| 1 | **hp_missing_sq**<br>_Déficit quadratique de PV ((1 - hp / max_hp)^2)_ | `+0.0226` | Neutre (~0) | Pénalise de plus en plus fortement les dégâts subis quand les PV sont déjà bas | Accepte de prendre des dégâts même à bas PV |
| 2 | **critical_hp**<br>_Signal d'urgence vitale (1.0 si hp <= 2, sinon 0.0)_ | `-0.0804` | Neutre (~0) | Évite à tout prix de tomber à 2 PV ou moins après la riposte ennemie | Ignore le seuil critique de 2 PV |
| 3 | **free_neighbors**<br>_Proportion de cases adjacentes orthogonales marchables (/ 4.0)_ | `-0.2968` | Modéré (-) | Préfère se coller aux murs / coins (réduit les angles d'approche) | Préfère les cases dégagées au centre (évite de se faire bloquer dans un coin) |
| 4 | **remaining_move**<br>_Points de déplacement restants ce tour (move_total / 12.0)_ | `-0.0494` | Neutre (~0) | Consomme volontiers tout son mouvement pour se déplacer | Conserve ses points de mouvement (évite les déplacements inutiles) |
| 5 | **remaining_attack**<br>_Points d'attaque restants ce tour (attack_total / 12.0)_ | `-0.3384` | Modéré (-) | Dépense ses points d'attaque dès qu'une attaque est valide (encourage AttackAction) | Garde ses points d'attaque sans attaquer (inhibe AttackAction) |
| 6 | **real_incoming_damage**<br>_Dégâts réels subis à la fin du tour via LoS et portée ennemie (/ 6.0)_ | `-0.2445` | Neutre (~0) | Fuit les cases exposées au tir ennemi (se met à couvert derrière les murs) | S'expose volontairement aux tirs ennemis (comportement suicidaire) |
| 7 | **is_completely_safe**<br>_1.0 si aucun monstre vivant n'a de ligne de vue et portée sur le joueur_ | `-0.1960` | Neutre (~0) | Cherche le contact direct même s'il risque de prendre des dégâts | Cherche activement à terminer son tour hors de portée / hors LoS des ennemis |
| 8 | **alive_monsters_ratio**<br>_Proportion de monstres encore vivants sur l'étage (count / 4.0)_ | `+0.0824` | Neutre (~0) | Incite fortement à achever les monstres (réduit le nombre d'attaquants) | Maintient les monstres en vie (contre-productif) |
| 9 | **sum_monsters_hp_ratio**<br>_Somme normalisée des PV des monstres vivants (sum(hp / base_hp) / 4.0)_ | `-0.4705` | Modéré (-) | Incite à infliger un maximum de dégâts aux monstres | Évite d'endommager les monstres |
| 10 | **min_monster_hp_ratio**<br>_Ratio de PV du monstre vivant le plus entamé (0.0 si aucun)_ | `-0.1594` | Neutre (~0) | Focus le monstre déjà blessé pour le tuer au plus vite | Dispense ses attaques sans finir les monstres entamés |
| 11 | **weakest_in_range_hp_ratio**<br>_Ratio de PV du monstre le plus faible à portée de tir (1.0 si aucun à portée)_ | `+0.0190` | Neutre (~0) | Se place à portée du monstre le plus faible pour le finir | Ignore les cibles faibles à portée |
| 12 | **min_monster_dist**<br>_Distance géométrique pondérée vers le monstre le plus proche (/ 15.0)_ | `-0.0629` | Neutre (~0) | Se rapproche du monstre le plus proche | Garde ses distances vis-à-vis du monstre le plus proche (kiting) |
| 13 | **mean_monster_dist**<br>_Distance géométrique pondérée moyenne vers tous les monstres vivants (/ 15.0)_ | `+0.0298` | Neutre (~0) | Reste proche du groupe de monstres | S'éloigne globalement du groupe de monstres |
| 14 | **can_hit_count**<br>_Proportion de monstres à portée et en ligne de vue du joueur (/ 4.0)_ | `-0.1101` | Neutre (~0) | Évite d'avoir des monstres à portée | Se place pour avoir des cibles à portée de tir |
| 15 | **can_be_hit_count**<br>_Proportion de monstres ayant le joueur à portée et en ligne de vue (/ 4.0)_ | `-0.1941` | Neutre (~0) | Évite d'être exposé à plusieurs monstres simultanément | Accepte l'exposition multiple |
| 16 | **has_kiting_advantage**<br>_1.0 si au moins un monstre est à portée de tir sans pouvoir riposter_ | `+0.2165` | Neutre (~0) | Ignore l'avantage de portée / couverture | Recherche le spot de kiting (tire sans pouvoir être touché en retour) |
