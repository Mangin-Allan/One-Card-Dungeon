# Les IA du jeu sur des cartes jamais vues

100 parties par classe et par carte, mêmes seeds partout. Seule la disposition des salles change entre les cartes (monstres, ordre, stats et nombre identiques : `test_ia/cartes_test.py`).

**Écart** : victoires sur la moins bonne carte de test, moins victoires sur la carte d'entraînement. Sur 100 parties, un écart de moins de ~15 points peut venir des dés.

## Solo

| Classe | Entraînement | Test1 | Test2 | Écart |
| :--- | :---: | :---: | :---: | :---: |
| simulation_019 (record) | 62 % (10.5 ét.) | 43 % (9.9 ét.) | 26 % (6.4 ét.) | -36 pts |
| simulation_020 (record) | 62 % (9.6 ét.) | 14 % (3.6 ét.) | 6 % (3.5 ét.) | -56 pts |
| simulation_021 (record) | 35 % (9.6 ét.) | 45 % (10.5 ét.) | 20 % (6.3 ét.) | -15 pts |
| simulation_023 (record) | 46 % (8.9 ét.) | 10 % (4.7 ét.) | 11 % (4.5 ét.) | -36 pts |
| simulation_020 gén. 100 n°1 | 64 % (9.7 ét.) | 56 % (9.3 ét.) | 23 % (6.4 ét.) | -41 pts |
| simulation_020 gén. 100 n°2 | 54 % (9.6 ét.) | 23 % (5.0 ét.) | 13 % (4.8 ét.) | -41 pts |
| simulation_020 gén. 100 n°3 | 47 % (8.2 ét.) | 13 % (3.1 ét.) | 1 % (2.5 ét.) | -46 pts |
| simulation_023 gén. 100 n°1 | 46 % (8.9 ét.) | 10 % (4.7 ét.) | 11 % (4.5 ét.) | -36 pts |
| simulation_023 gén. 100 n°2 | 40 % (9.1 ét.) | 23 % (6.0 ét.) | 18 % (5.7 ét.) | -22 pts |
| simulation_023 gén. 100 n°3 | 34 % (9.0 ét.) | 30 % (8.9 ét.) | 10 % (4.9 ét.) | -24 pts |
