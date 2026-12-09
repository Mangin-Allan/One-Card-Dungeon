# Stratégie du couple — duo/simulation_030

**Checkpoints :** générations 25, 50, 75, 100  
**Parties rejouées :** 100 par couple, sur les mêmes seeds Medium duo  
**Généré par :** `test_ia/evolution_strategie_duo.py`

> *(parties)* : mesuré en rejouant le meilleur couple. *(poids)* : lu dans les génomes, une tendance seulement. Ouvreur = joueur 1, il joue en premier à chaque tour ; finisseur = joueur 2.

## 1. En bref

**Gén. 25** : 0% de victoires, 3.8 étages, 0% des victoires avec un joueur mort, 3.7 cases entre les joueurs en moyenne *(parties)*
- Ouvreur : **Sniper régénérant** (cherche à frapper fort et de loin, et prend souvent le soin (61% des récompenses)) ; en combat il **encaisse (tank)** (61% des dégâts encaissés, 51% des monstres tués) ; plus gros dé en Défense (48% des tours)
- Finisseur : **Équilibré** (répartit ses améliorations sans stat dominante) ; en combat il **partage le combat** (39% des dégâts encaissés, 49% des monstres tués) ; plus gros dé en Défense (51% des tours)

**Gén. 50** : 31% de victoires, 7.8 étages, 10% des victoires avec un joueur mort, 3.0 cases entre les joueurs en moyenne *(parties)*
- Ouvreur : **Tank régénérant** (mise presque tout sur la défense pour encaisser les coups, et prend souvent le soin (39% des récompenses)) ; en combat il **partage le combat** (54% des dégâts encaissés, 53% des monstres tués) ; plus gros dé en Déplacement (44% des tours)
- Finisseur : **Tank bagarreur régénérant** (monte surtout la défense, avec assez d'attaque pour finir les salles, et prend souvent le soin (38% des récompenses)) ; en combat il **partage le combat** (46% des dégâts encaissés, 47% des monstres tués) ; plus gros dé en Défense (43% des tours)

**Gén. 75** : 49% de victoires, 8.3 étages, 14% des victoires avec un joueur mort, 3.8 cases entre les joueurs en moyenne *(parties)*
- Ouvreur : **Tank régénérant** (mise presque tout sur la défense pour encaisser les coups, et prend souvent le soin (32% des récompenses)) ; en combat il **partage le combat** (44% des dégâts encaissés, 50% des monstres tués) ; plus gros dé en Déplacement (41% des tours)
- Finisseur : **Tank bagarreur régénérant** (monte surtout la défense, avec assez d'attaque pour finir les salles, et prend souvent le soin (33% des récompenses)) ; en combat il **partage le combat** (56% des dégâts encaissés, 50% des monstres tués) ; plus gros dé en Défense (47% des tours)

**Gén. 100** : 48% de victoires, 8.7 étages, 8% des victoires avec un joueur mort, 3.9 cases entre les joueurs en moyenne *(parties)*
- Ouvreur : **Tank** (mise presque tout sur la défense pour encaisser les coups) ; en combat il **partage le combat** (42% des dégâts encaissés, 49% des monstres tués) ; plus gros dé en Déplacement (40% des tours)
- Finisseur : **Tank bagarreur régénérant** (monte surtout la défense, avec assez d'attaque pour finir les salles, et prend souvent le soin (30% des récompenses)) ; en combat il **partage le combat** (58% des dégâts encaissés, 51% des monstres tués) ; plus gros dé en Défense (47% des tours)

**Record (gén. 93)** : 63% de victoires, 9.3 étages, 11% des victoires avec un joueur mort, 3.8 cases entre les joueurs en moyenne *(parties)*
- Ouvreur : **Tank** (mise presque tout sur la défense pour encaisser les coups) ; en combat il **partage le combat** (43% des dégâts encaissés, 44% des monstres tués) ; plus gros dé en Déplacement (44% des tours)
- Finisseur : **Tank bagarreur régénérant** (monte surtout la défense, avec assez d'attaque pour finir les salles, et prend souvent le soin (31% des récompenses)) ; en combat il **partage le combat** (57% des dégâts encaissés, 56% des monstres tués) ; plus gros dé en Défense (44% des tours)

**simulation_026 (référence)** : 83% de victoires, 10.9 étages, 29% des victoires avec un joueur mort, 3.9 cases entre les joueurs en moyenne *(parties)*
- Ouvreur : **Tank bagarreur régénérant** (monte surtout la défense, avec assez d'attaque pour finir les salles, et prend souvent le soin (37% des récompenses)) ; en combat il **encaisse (tank)** (65% des dégâts encaissés, 44% des monstres tués) ; plus gros dé en Défense (45% des tours)
- Finisseur : **Tank bagarreur** (monte surtout la défense, avec assez d'attaque pour finir les salles) ; en combat il **partage le combat** (35% des dégâts encaissés, 56% des monstres tués) ; plus gros dé en Déplacement (54% des tours)

## 2. Progression de l'entraînement

![Fitness](fitness.png)

## 3. Ce que fait chaque joueur *(parties)*

![Récompenses](recompenses_roles.png)

![Rôles](roles_combat.png)

| Couple | Rôle | Build | Dés | Encaisse | Visé | Tue | Morts / partie | Tours mort | Stats finales (mv/att/déf/port) |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Gén. 25 | Ouvreur | Sniper régénérant | Défense (48% des tours) | 61% | 57% | 51% | 1.38 | 6.1 | 1.0 / 1.6 / 1.1 / 2.8 |
| Gén. 25 | Finisseur | Équilibré | Défense (51% des tours) | 39% | 43% | 49% | 1.15 | 8.8 | 1.0 / 2.3 / 2.3 / 2.1 |
| Gén. 50 | Ouvreur | Tank régénérant | Déplacement (44% des tours) | 54% | 49% | 53% | 1.29 | 15.1 | 1.1 / 1.9 / 4.7 / 2.0 |
| Gén. 50 | Finisseur | Tank bagarreur régénérant | Défense (43% des tours) | 46% | 51% | 47% | 0.63 | 1.1 | 1.0 / 2.6 / 4.0 / 2.0 |
| Gén. 75 | Ouvreur | Tank régénérant | Déplacement (41% des tours) | 44% | 47% | 50% | 0.58 | 3.7 | 1.2 / 2.2 / 4.9 / 2.0 |
| Gén. 75 | Finisseur | Tank bagarreur régénérant | Défense (47% des tours) | 56% | 53% | 50% | 0.74 | 6.5 | 1.0 / 2.9 / 4.4 / 2.0 |
| Gén. 100 | Ouvreur | Tank | Déplacement (40% des tours) | 42% | 51% | 49% | 0.59 | 2.1 | 1.4 / 2.4 / 5.2 / 2.0 |
| Gén. 100 | Finisseur | Tank bagarreur régénérant | Défense (47% des tours) | 58% | 49% | 51% | 0.82 | 10.1 | 1.0 / 3.3 / 4.4 / 2.0 |
| Record (gén. 93) | Ouvreur | Tank | Déplacement (44% des tours) | 43% | 47% | 44% | 0.46 | 3.2 | 2.1 / 1.9 / 5.3 / 2.0 |
| Record (gén. 93) | Finisseur | Tank bagarreur régénérant | Défense (44% des tours) | 57% | 53% | 56% | 0.57 | 6.4 | 1.0 / 3.0 / 5.0 / 2.0 |
| simulation_026 (référence) | Ouvreur | Tank bagarreur régénérant | Défense (45% des tours) | 65% | 50% | 44% | 0.92 | 9.8 | 1.0 / 2.6 / 5.7 / 2.0 |
| simulation_026 (référence) | Finisseur | Tank bagarreur | Déplacement (54% des tours) | 35% | 50% | 56% | 0.18 | 0.6 | 1.0 / 4.1 / 5.8 / 2.0 |

**Où meurent les joueurs** (morts par étage, sur 100 parties) :

- Gén. 25, ouvreur : étage 2 : 13, étage 3 : 52, étage 4 : 28, étage 5 : 3, étage 6 : 8, étage 7 : 19, étage 8 : 10, étage 9 : 1, étage 10 : 3, étage 12 : 1
- Gén. 25, finisseur : étage 2 : 5, étage 3 : 51, étage 4 : 22, étage 6 : 6, étage 7 : 18, étage 8 : 9, étage 9 : 1, étage 10 : 2, étage 12 : 1
- Gén. 50, ouvreur : étage 1 : 2, étage 2 : 4, étage 3 : 50, étage 4 : 15, étage 6 : 3, étage 7 : 8, étage 8 : 23, étage 10 : 1, étage 11 : 3, étage 12 : 20
- Gén. 50, finisseur : étage 2 : 2, étage 3 : 12, étage 4 : 8, étage 5 : 1, étage 6 : 1, étage 7 : 1, étage 8 : 18, étage 11 : 3, étage 12 : 17
- Gén. 75, ouvreur : étage 2 : 4, étage 3 : 13, étage 4 : 7, étage 7 : 4, étage 8 : 17, étage 11 : 1, étage 12 : 12
- Gén. 75, finisseur : étage 2 : 1, étage 3 : 26, étage 4 : 8, étage 6 : 1, étage 7 : 3, étage 8 : 19, étage 9 : 2, étage 10 : 2, étage 11 : 3, étage 12 : 9
- Gén. 100, ouvreur : étage 2 : 3, étage 3 : 9, étage 4 : 12, étage 6 : 1, étage 7 : 3, étage 8 : 15, étage 10 : 1, étage 11 : 1, étage 12 : 14
- Gén. 100, finisseur : étage 2 : 5, étage 3 : 27, étage 4 : 12, étage 5 : 1, étage 6 : 2, étage 7 : 5, étage 8 : 18, étage 12 : 12
- Record (gén. 93), ouvreur : étage 2 : 4, étage 3 : 12, étage 4 : 4, étage 7 : 4, étage 8 : 16, étage 12 : 6
- Record (gén. 93), finisseur : étage 2 : 1, étage 3 : 17, étage 4 : 6, étage 7 : 8, étage 8 : 15, étage 9 : 2, étage 10 : 1, étage 12 : 7
- simulation_026 (référence), ouvreur : étage 1 : 1, étage 2 : 3, étage 3 : 27, étage 4 : 4, étage 6 : 2, étage 7 : 8, étage 8 : 19, étage 10 : 1, étage 11 : 1, étage 12 : 26
- simulation_026 (référence), finisseur : étage 3 : 7, étage 4 : 1, étage 8 : 8, étage 12 : 2

## 4. Ce que les génomes privilégient *(poids)*

![Poids coopération](poids_cooperation.png)

### Génération 25

**Ouvreur** : build Défense (+0.33) > Attaque (+0.20) > Move (-0.09) > Portée (-0.26)
- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).
- Coopération (traits nets) : aucun

**Finisseur** : build Attaque (+0.20) > Portée (+0.03) > Défense (-0.04) > Move (-0.11)
- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).
- Coopération (traits nets) : Seul : menace -0.33

### Génération 50

**Ouvreur** : build Défense (+0.37) > Attaque (-0.06) > Move (-0.10) > Portée (-0.29)
- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).
- Coopération (traits nets) : aucun

**Finisseur** : build Portée (+0.11) > Défense (+0.03) > Attaque (+0.00) > Move (-0.33)
- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).
- Coopération (traits nets) : aucun

### Génération 75

**Ouvreur** : build Défense (+0.38) > Portée (-0.11) > Attaque (-0.15) > Move (-0.20)
- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).
- Coopération (traits nets) : aucun

**Finisseur** : build Portée (+0.15) > Défense (+0.09) > Attaque (+0.05) > Move (-0.47)
- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).
- Coopération (traits nets) : Menace sur l'équipier -0.25, Récompense : durée de l'étage à deux -0.29

### Génération 100

**Ouvreur** : build Défense (+0.38) > Portée (-0.15) > Move (-0.17) > Attaque (-0.22)
- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).
- Coopération (traits nets) : Récompense : durée de l'étage à deux -0.27

**Finisseur** : build Portée (+0.18) > Défense (+0.09) > Attaque (+0.01) > Move (-0.47)
- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).
- Coopération (traits nets) : Menace sur l'équipier -0.27, Récompense : durée de l'étage à deux -0.30

## 5. Limites

- Les poids « top » sont ceux des 10 meilleurs couples du checkpoint.
- Les rôles (« encaisse », « tue ») sont lus avec des seuils de 60 % / 40 % : des choix de lecture.
- « Monstres qui le visent » : à chaque riposte, les monstres dont il est le joueur le plus proche.
- 100 parties par couple : quelques points de victoires d'écart ne sont pas significatifs.
