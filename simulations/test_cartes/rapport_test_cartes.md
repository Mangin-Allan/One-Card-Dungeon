# Les IA du jeu sur des cartes jamais vues

100 parties par classe et par carte, mêmes seeds partout. Seule la disposition des salles change entre les cartes (monstres, ordre, stats et nombre identiques : `test_ia/cartes_test.py`).

**Écart** : victoires sur la moins bonne carte de test, moins victoires sur la carte d'entraînement. Sur 100 parties, un écart de moins de ~15 points peut venir des dés.

## Solo

| Classe | Entraînement | Test1 | Test2 | Écart |
| :--- | :---: | :---: | :---: | :---: |
| Barbarian | 62 % (9.6 ét.) | 14 % (3.6 ét.) | 6 % (3.5 ét.) | -56 pts |
| Witch | 70 % (10.7 ét.) | 65 % (9.8 ét.) | 27 % (5.2 ét.) | -43 pts |
| Ranger | 48 % (9.2 ét.) | 45 % (9.7 ét.) | 25 % (6.3 ét.) | -23 pts |
| PlayerBase | 37 % (8.3 ét.) | 11 % (5.7 ét.) | 8 % (3.6 ét.) | -29 pts |

## Duo (couples du jeu)

| Classe | Entraînement | Test1 | Test2 | Écart |
| :--- | :---: | :---: | :---: | :---: |
| Barbarian | 81 % (10.7 ét.) | 62 % (9.6 ét.) | 41 % (7.7 ét.) | -40 pts |
| Witch | 89 % (11.4 ét.) | 60 % (10.4 ét.) | 48 % (8.0 ét.) | -41 pts |
| Ranger | 73 % (10.7 ét.) | 54 % (10.1 ét.) | 28 % (7.2 ét.) | -45 pts |
| PlayerBase | 83 % (10.9 ét.) | 50 % (9.4 ét.) | 23 % (5.3 ét.) | -60 pts |
