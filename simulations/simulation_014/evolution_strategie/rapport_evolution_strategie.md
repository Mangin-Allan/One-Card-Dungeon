# Évolution de la stratégie de l'IA — simulation_014

**Checkpoints analysés :** générations 25, 50, 75, 100  
**Parties rejouées :** 30 par checkpoint, sur les mêmes seeds  
**Généré par :** `test_ia/evolution_strategie.py`

> **Comment lire ce rapport.** Les conclusions marquées *(parties)* viennent de parties réellement rejouées avec le meilleur génome : c'est ce que l'IA fait. Celles marquées *(poids)* viennent des poids du génome : elles indiquent une tendance, pas un comportement garanti, car un poids n'a de sens que comparé aux autres.

## 1. En bref

- **Stratégie finale (gén. 100) :** **Tank bagarreur**, l'IA monte surtout la défense, avec assez d'attaque pour finir les salles. *(parties)*
- **La stratégie a changé en cours de route :** Tank bagarreur → Tank régénérant *(parties)*
- **Victoires :** 23% à la gén. 25 → 33% à la gén. 100 *(parties)*
- **Étages franchis en moyenne :** 7.3 → 9.0 *(parties)*
- **Préférence de build à la gén. 100 :** Défense (+0.35) > Attaque (+0.05) > Portée (-0.05) > Move (-0.10) *(poids)*

## 2. Progression de l'entraînement

![Fitness](fitness.png)

| Génération | Meilleure fitness | Fitness moyenne |
| :---: | :---: | :---: |
| 25 | 5152 | 1546 |
| 50 | 6128 | 2143 |
| 75 | 7380 | 1690 |
| 100 | 6653 | 1602 |

La meilleure fitness d'une génération est le meilleur de plusieurs scores bruités : elle surestime le vrai niveau. Les parties rejouées (§ 3) donnent une mesure plus fiable.

## 3. Ce que l'IA fait vraiment *(parties)*

![Récompenses](recompenses.png)

| Génération | Stratégie | Soin | Move | Attaque | Défense | Portée | Victoires | Étages | Dégâts subis | Fitness |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 25 | Tank bagarreur | 1.8 | 0.0 | 1.6 | 3.7 | 0.0 | 23% | 7.3 | 11.1 | 5081 ± 4731 |
| 50 | Tank bagarreur | 1.3 | 0.0 | 2.2 | 4.2 | 0.0 | 33% | 8.1 | 11.0 | 6264 ± 4847 |
| 75 | Tank régénérant | 2.8 | 0.0 | 1.4 | 4.4 | 0.0 | 30% | 8.8 | 14.7 | 6619 ± 4434 |
| 100 | Tank bagarreur | 2.4 | 0.0 | 1.9 | 4.3 | 0.0 | 33% | 9.0 | 14.6 | 6965 ± 4484 |

Les récompenses sont des moyennes par partie : une partie perdue tôt en prend moins.

### Quelle récompense à quel moment (génération 100)

![Récompenses par étage](recompenses_par_etage.png)

- Fin de l'étage 1 : **+1 Défense** dans 93% des cas (30 parties arrivées là)
- Fin de l'étage 2 : **+1 Défense** dans 52% des cas (27 parties arrivées là)
- Fin de l'étage 3 : **+1 Défense** dans 85% des cas (27 parties arrivées là)
- Fin de l'étage 4 : **+1 Défense** dans 96% des cas (27 parties arrivées là)
- Fin de l'étage 5 : **+1 Défense** dans 81% des cas (26 parties arrivées là)
- Fin de l'étage 6 : **Soin (PV au max)** dans 61% des cas (23 parties arrivées là)
- Fin de l'étage 7 : **+1 Attaque** dans 64% des cas (22 parties arrivées là)
- Fin de l'étage 8 : **+1 Attaque** dans 57% des cas (21 parties arrivées là)
- Fin de l'étage 9 : **+1 Attaque** dans 95% des cas (21 parties arrivées là)
- Fin de l'étage 10 : **Soin (PV au max)** dans 67% des cas (18 parties arrivées là)
- Fin de l'étage 11 : **Soin (PV au max)** dans 71% des cas (17 parties arrivées là)

## 4. Ce que le génome privilégie *(poids)*

### Build : quelle stat améliorer en fin d'étage

![Poids du build](poids_build.png)

Seul l'**ordre** entre ces quatre poids compte : en fin d'étage, l'IA compare les plateaux obtenus avec chaque récompense, et la stat au poids le plus haut l'emporte (à autres features égales).

- Gén. 25 : Défense (+0.57) > Move (+0.06) > Attaque (+0.04) > Portée (-0.07)
- Gén. 50 : Défense (+0.38) > Attaque (+0.19) > Portée (+0.18) > Move (-0.17)
- Gén. 75 : Défense (+0.45) > Portée (+0.13) > Attaque (+0.13) > Move (-0.15)
- Gén. 100 : Défense (+0.35) > Attaque (+0.05) > Portée (-0.05) > Move (-0.10)

### Style de combat

![Poids du style](poids_style.png)

Chaque indicateur regroupe plusieurs poids, avec un signe choisi pour que **positif = l'IA recherche ce comportement**. Seuls les points pleins sont des traits nets : hors de la zone neutre, et les 10 meilleurs sont d'accord sur le signe.

**Génération 25**

- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).

**Génération 50**

- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).

**Génération 75**

- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).

**Génération 100**

- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).

## 5. Limites

- Les poids « population » sont ceux des 10 meilleurs du checkpoint, pas de toute la population.
- Les poids des dés ne sont pas analysés : avec `PLANIFIER_DES = True`, ils ne servent pas.
- 30 parties par checkpoint : un écart de quelques points de pourcentage de victoires n'est pas significatif.
- Les seuils qui donnent les noms de stratégie (ex. défense ≥ 50 % des améliorations) sont des choix de lecture, définis dans `nommer_build`.
