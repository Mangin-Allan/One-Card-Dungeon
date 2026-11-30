# Évolution de la stratégie de l'IA — simulation_007

**Checkpoints analysés :** générations 25  
**Parties rejouées :** 30 par checkpoint, sur les mêmes seeds  
**Généré par :** `test_ia/evolution_strategie.py`

> **Comment lire ce rapport.** Les conclusions marquées *(parties)* viennent de parties réellement rejouées avec le meilleur génome : c'est ce que l'IA fait. Celles marquées *(poids)* viennent des poids du génome : elles indiquent une tendance, pas un comportement garanti, car un poids n'a de sens que comparé aux autres.

> ⚠️ Seulement 1 checkpoint(s) : les courbes ont très peu de points.

## 1. En bref

- **Stratégie finale (gén. 25) :** **Tank bagarreur**, l'IA monte surtout la défense, avec assez d'attaque pour finir les salles. *(parties)*
- **La stratégie est restée la même** sur tous les checkpoints (Tank bagarreur) *(parties)*
- **Victoires :** 17% à la gén. 25 → 17% à la gén. 25 *(parties)*
- **Étages franchis en moyenne :** 7.1 → 7.1 *(parties)*
- **Préférence de build à la gén. 25 :** Défense (+0.23) > Portée (+0.08) > Attaque (-0.11) > Move (-0.41) *(poids)*

## 2. Progression de l'entraînement

![Fitness](fitness.png)

| Génération | Meilleure fitness | Fitness moyenne |
| :---: | :---: | :---: |
| 25 | 4684 | 2279 |

La meilleure fitness d'une génération est le meilleur de plusieurs scores bruités : elle surestime le vrai niveau. Les parties rejouées (§ 3) donnent une mesure plus fiable.

## 3. Ce que l'IA fait vraiment *(parties)*

![Récompenses](recompenses.png)

| Génération | Stratégie | Soin | Move | Attaque | Défense | Portée | Victoires | Étages | Dégâts subis | Fitness |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 25 | Tank bagarreur | 1.3 | 0.0 | 1.5 | 3.7 | 0.3 | 17% | 7.1 | 11.3 | 4299 ± 3398 |

Les récompenses sont des moyennes par partie : une partie perdue tôt en prend moins.

### Quelle récompense à quel moment (génération 25)

![Récompenses par étage](recompenses_par_etage.png)

- Fin de l'étage 1 : **+1 Défense** dans 93% des cas (30 parties arrivées là)
- Fin de l'étage 2 : **+1 Défense** dans 61% des cas (23 parties arrivées là)
- Fin de l'étage 3 : **+1 Défense** dans 77% des cas (22 parties arrivées là)
- Fin de l'étage 4 : **+1 Défense** dans 95% des cas (22 parties arrivées là)
- Fin de l'étage 5 : **+1 Défense** dans 91% des cas (22 parties arrivées là)
- Fin de l'étage 6 : **+1 Défense** dans 53% des cas (17 parties arrivées là)
- Fin de l'étage 7 : **+1 Attaque** dans 71% des cas (17 parties arrivées là)
- Fin de l'étage 8 : **Soin (PV au max)** dans 50% des cas (14 parties arrivées là)
- Fin de l'étage 9 : **+1 Attaque** dans 100% des cas (14 parties arrivées là)
- Fin de l'étage 10 : **+1 Attaque** dans 43% des cas (14 parties arrivées là)
- Fin de l'étage 11 : **Soin (PV au max)** dans 42% des cas (12 parties arrivées là)

## 4. Ce que le génome privilégie *(poids)*

### Build : quelle stat améliorer en fin d'étage

![Poids du build](poids_build.png)

Seul l'**ordre** entre ces quatre poids compte : en fin d'étage, l'IA compare les plateaux obtenus avec chaque récompense, et la stat au poids le plus haut l'emporte (à autres features égales).

- Gén. 25 : Défense (+0.23) > Portée (+0.08) > Attaque (-0.11) > Move (-0.41)

### Style de combat

![Poids du style](poids_style.png)

Chaque indicateur regroupe plusieurs poids, avec un signe choisi pour que **positif = l'IA recherche ce comportement**. Seuls les points pleins sont des traits nets : hors de la zone neutre, et les 10 meilleurs sont d'accord sur le signe.

**Génération 25**

- **Veut vider la salle vite** : oui (indicateur +0.25)

## 5. Limites

- Les poids « population » sont ceux des 10 meilleurs du checkpoint, pas de toute la population.
- Les poids des dés ne sont pas analysés : avec `PLANIFIER_DES = True`, ils ne servent pas.
- 30 parties par checkpoint : un écart de quelques points de pourcentage de victoires n'est pas significatif.
- Les seuils qui donnent les noms de stratégie (ex. défense ≥ 50 % des améliorations) sont des choix de lecture, définis dans `nommer_build`.
