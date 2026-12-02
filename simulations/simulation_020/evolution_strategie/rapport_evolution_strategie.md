# Évolution de la stratégie de l'IA — simulation_020

**Checkpoints analysés :** générations 25, 50  
**Parties rejouées :** 30 par checkpoint, sur les mêmes seeds  
**Généré par :** `test_ia/evolution_strategie.py`

> **Comment lire ce rapport.** Les conclusions marquées *(parties)* viennent de parties réellement rejouées avec le meilleur génome : c'est ce que l'IA fait. Celles marquées *(poids)* viennent des poids du génome : elles indiquent une tendance, pas un comportement garanti, car un poids n'a de sens que comparé aux autres.

> ⚠️ Seulement 2 checkpoint(s) : les courbes ont très peu de points.

## 1. En bref

- **Stratégie finale (gén. 50) :** **Tank**, l'IA mise presque tout sur la défense pour encaisser les coups. *(parties)*
- **La stratégie a changé en cours de route :** Tank bagarreur → Tank *(parties)*
- **Victoires :** 23% à la gén. 25 → 33% à la gén. 50 *(parties)*
- **Étages franchis en moyenne :** 7.1 → 7.2 *(parties)*
- **Préférence de build à la gén. 50 :** Défense (+0.11) > Move (+0.02) > Portée (-0.13) > Attaque (-0.18) *(poids)*

## 2. Progression de l'entraînement

![Fitness](fitness.png)

| Génération | Meilleure fitness | Fitness moyenne |
| :---: | :---: | :---: |
| 25 | 6783 | 2327 |
| 50 | 9657 | 2914 |

La meilleure fitness d'une génération est le meilleur de plusieurs scores bruités : elle surestime le vrai niveau. Les parties rejouées (§ 3) donnent une mesure plus fiable.

## 3. Ce que l'IA fait vraiment *(parties)*

![Récompenses](recompenses.png)

| Génération | Stratégie | Soin | Move | Attaque | Défense | Portée | Victoires | Étages | Dégâts subis | Fitness |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 25 | Tank bagarreur | 1.9 | 0.0 | 1.3 | 3.6 | 0.0 | 23% | 7.1 | 11.9 | 5143 ± 4776 |
| 50 | Tank | 1.0 | 0.0 | 1.4 | 4.5 | 0.0 | 33% | 7.2 | 8.7 | 5633 ± 5062 |

Les récompenses sont des moyennes par partie : une partie perdue tôt en prend moins.

### Quelle récompense à quel moment (génération 50)

![Récompenses par étage](recompenses_par_etage.png)

- Fin de l'étage 1 : **+1 Défense** dans 100% des cas (30 parties arrivées là)
- Fin de l'étage 2 : **+1 Défense** dans 86% des cas (28 parties arrivées là)
- Fin de l'étage 3 : **+1 Défense** dans 100% des cas (27 parties arrivées là)
- Fin de l'étage 4 : **+1 Défense** dans 100% des cas (27 parties arrivées là)
- Fin de l'étage 5 : **+1 Défense** dans 100% des cas (25 parties arrivées là)
- Fin de l'étage 6 : **Soin (PV au max)** dans 77% des cas (13 parties arrivées là)
- Fin de l'étage 7 : **+1 Attaque** dans 92% des cas (13 parties arrivées là)
- Fin de l'étage 8 : **+1 Attaque** dans 92% des cas (12 parties arrivées là)
- Fin de l'étage 9 : **+1 Attaque** dans 100% des cas (12 parties arrivées là)
- Fin de l'étage 10 : **Soin (PV au max)** dans 80% des cas (10 parties arrivées là)
- Fin de l'étage 11 : **Soin (PV au max)** dans 70% des cas (10 parties arrivées là)

## 4. Ce que le génome privilégie *(poids)*

### Build : quelle stat améliorer en fin d'étage

![Poids du build](poids_build.png)

Seul l'**ordre** entre ces quatre poids compte : en fin d'étage, l'IA compare les plateaux obtenus avec chaque récompense, et la stat au poids le plus haut l'emporte (à autres features égales).

- Gén. 25 : Défense (+0.22) > Move (-0.09) > Attaque (-0.13) > Portée (-0.13)
- Gén. 50 : Défense (+0.11) > Move (+0.02) > Portée (-0.13) > Attaque (-0.18)

### Style de combat

![Poids du style](poids_style.png)

Chaque indicateur regroupe plusieurs poids, avec un signe choisi pour que **positif = l'IA recherche ce comportement**. Seuls les points pleins sont des traits nets : hors de la zone neutre, et les 10 meilleurs sont d'accord sur le signe.

**Génération 25**

- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).

**Génération 50**

- Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25).

## 5. Limites

- Les poids « population » sont ceux des 10 meilleurs du checkpoint, pas de toute la population.
- Les poids des dés ne sont pas analysés : avec `PLANIFIER_DES = True`, ils ne servent pas.
- 30 parties par checkpoint : un écart de quelques points de pourcentage de victoires n'est pas significatif.
- Les seuils qui donnent les noms de stratégie (ex. défense ≥ 50 % des améliorations) sont des choix de lecture, définis dans `nommer_build`.
