# Décisions de conception de l'IA génétique

**Branches :** `feat/ia/optiGenetique` → `feat/ia/multiDifficulte` → `feat/ia/skills` | **Fichiers :** `test_ia/` (entraînement), `ocd_lib/src/ocd_lib/ai/` (bot du jeu) | **Mis à jour :** 3 décembre 2026

Ce document garde la trace des choix faits sur l'IA, de leurs raisons, et des idées écartées. Deux rapports détaillent des points précis : [rapport_record_validation.md](rapport_record_validation.md) (record jugé sur des parties fixes) et [rapport_planification_des.md](rapport_planification_des.md) (choix des dés par simulation du tour).

## En bref

- L'IA note chaque plateau avec un **produit scalaire** entre des poids (le génome) et des features (le vecteur). Un algorithme génétique cherche les poids.
- **Un génome par classe**, avec le même vecteur pour toutes. La classe est choisie au lancement de l'entraînement. Le Paladin, sans skill, joue comme PlayerBase.
- **La fitness est le score brut** d'une partie : étages franchis, bonus de victoire, dégâts, durée.
- **On entraîne sur Medium uniquement.** Easy et Hard servent à vérifier que l'IA a appris le jeu et pas la carte.
- **Génomes du jeu, en Medium :** Barbarian sim 020 (**72 %**), Witch sim 022 (**70 %**), Ranger sim 028 (46,5 %), PlayerBase et Paladin sim 013 (41 %).

---

## 1. Le principe

À chaque décision, le bot simule les actions possibles sur des copies de la partie, puis note les plateaux obtenus :

| Décision | Comment | Vecteur noté |
| :--- | :--- | :--- |
| Placement des dés | chaque assignation est jouée avec le tour qui suit, puis la riposte des monstres | vecteur d'action |
| Déplacements et attaques | beam search (largeur 8, 4 actions max par tour), puis riposte sur les 12 meilleures fins | vecteur d'action |
| Récompense de fin d'étage | chaque récompense est essayée | vecteur de récompense |

La note est `poids · features`. Comme la note est **linéaire**, une feature ne sert que si sa valeur **change entre les options comparées**. Une valeur identique pour toutes les options ajoute la même constante partout et ne change aucun choix. C'est la règle qui a guidé toutes les décisions sur le vecteur (§ 2).

## 2. Le vecteur

### État actuel : 47 poids

| Bloc | Poids | Contenu |
| :--- | :---: | :--- |
| Action : état du joueur | 9 | PV, cases libres autour, move et attaque du tour, dégâts reçus et menacés |
| Action : monstres | 9 | nombre, PV, distances, monstres à portée dans les deux sens, tir sans riposte |
| Action : menace relative | 3 | marge avant la zone d'attaque des monstres, tir sans riposte possible, riposte mortelle |
| Action : prochain tour | 4 | frapper, bloquer la riposte, tuer, cases de repli, avec un dé moyen |
| Action : skill | 1 | le skill peut-il encore servir (0 pour une classe sans skill) |
| Récompense : bilan | 14 | PV, stats, chances au dé de percer ou d'encaisser, durée et survie estimées du prochain étage |
| Récompense : placement | 4 | portée et move face aux monstres du prochain étage |
| Récompense : skill du Ranger | 1 | chance au dé que la portée plus le dé du skill dépasse la portée du prochain monstre (0 pour une autre classe) |
| Récompense : étages restants | 2 | durée moyenne pour vider chaque étage restant (attaque du joueur), dégâts moyens par tour de chaque étage restant (défense du joueur) |

Les réglages sont en tête de `convertor.py` et **écrits dans chaque génome** (`"features"` dans `best_genome.json`). Le bot du jeu reconstruit le vecteur d'après ces réglages : des génomes de versions différentes marchent côte à côte.

### Décisions sur le vecteur

**Retrait de `level_progress` et des poids des dés.** La progression dans le donjon est la même pour toutes les actions d'un tour, et les poids des dés ne servent plus depuis que les dés sont choisis par simulation du tour.

**Feature du skill plutôt qu'un « one-hot » de la classe.** Mettre la classe dans le vecteur ne servirait à rien : elle est la même pour toutes les options comparées. La feature `skill_available`, elle, passe de 1 à 0 quand le skill est dépensé. Son poids apprend donc ce que coûte le fait d'utiliser le skill.

**Feature des étages restants (après deux essais).** Le Barbarian de la sim 019 mettait toutes ses récompenses en défense et arrivait avec 1 d'attaque face à des monstres en défense 7 (étages 3, 7, 11). Il ne perçait que sur un 6, pour 1 PV par coup : d'où des timeouts et des morts.

1. **Chance de percer le monstre le plus défensif : retirée.** Eliott a relevé que la défense maximale des étages restants est quasi constante (7). Face à une défense fixe, la chance de percer vaut exactement `attaque / 6`, une feature qui existe déjà. Elle était donc redondante.
2. **Durée pour tuer le monstre le plus défensif : gardée pour la sim 020.** Elle n'est pas linéaire en attaque (30, 15, 10 puis 7,5 tours pour une attaque de 1 à 4) : le premier point d'attaque compte beaucoup plus que les suivants, ce que `attaque / 6` ne dit pas. Elle combine une valeur fixe et ce qui change entre les options (l'attaque), comme les features de menace relative.
3. **Durée moyenne pour vider chaque étage restant : version actuelle (sim 021).** L'analyse des défaites de la sim 020 montrait aussi des morts à l'étage 6 (3 monstres en défense 4, avec 1 d'attaque). Le **maximum** sur les étages restants aurait toujours été l'étage 11 en Medium : les autres étages n'auraient jamais compté. La **moyenne** fait compter chaque étage.
4. **Dégâts moyens par tour de chaque étage restant : ajoutés (sims 026 et suivantes).** La durée ne dépend que de l'attaque : seule l'attaque voyait les étages à venir, la défense ne voyait que le prochain étage. Les sims 021 et 023 meurent beaucoup moins aux étages 2 et 6 que la 020, mais 26 à 30 % de leurs parties finissent au Demon de l'étage 12. Une feature par stat : la nouvelle ne dépend que de la défense, face à l'attaque et au nombre des monstres. La survie n'est pas reprise, car elle mélange PV, attaque et défense. Résultat (sims 026 et 027) : aucun gain, 38,5 % et 40,5 % contre 41 % et 43,5 %, et toujours 28 à 30 % de morts à l'étage 12.

**Skill du Ranger dans le choix des récompenses (sims 028 et suivantes).** Le Ranger n'utilisait presque pas son skill : 1 fois en 100 parties pour la sim 025, 27 fois pour la 027 (3 % des étages, surtout pour poser un dé de 1 ou 2). Il ne prenait jamais de récompense Portée. Le vecteur des récompenses ne voyait que la portée de base face au prochain monstre, sans le dé que le skill peut y ajouter. La nouvelle feature est la chance au dé de dépasser la portée du prochain monstre avec ce dé, sur le modèle des chances de percer et d'encaisser. Elle sature : une fois la portée du monstre dépassée à coup sûr, plus de portée n'apporte rien.

Idée écartée : faire baisser la valeur de `skill_available` au fil de l'étage (le skill se recharge à chaque étage). Elle décrirait une stratégie (« dépense ton skill avant la fin »), au lieu de laisser le génome la trouver.

Ces features sont calculées à partir de la carte jouée : sur une autre carte, elles lisent d'autres monstres. Elles ne codent ni étage ni monstre précis.

**Rejeu refusé si les features diffèrent.** Les sims 020 et 021 ont toutes deux 45 poids, mais pas la même dernière feature. `party_simulator.py` et `evolution_strategie.py` comparent les réglages du génome à ceux du code et refusent un rejeu faux. Une ancienne simulation se rejoue avec le code de son commit (`git worktree add <dossier> <commit>`).

## 3. La fitness

### Barème d'une partie (`compute_fitness`)

| Élément | Points |
| :--- | :--- |
| Étages franchis | `étages^1,5 × 150` (12 étages ≈ 6 235) |
| Victoire | + 5 000 |
| Monstre tué | + 40 |
| Dégât infligé / subi | + 4 / − 3 par PV |
| PV restants | jusqu'à + 60 |
| Tour joué | − 1 |
| Tours au-delà de 12 par étage franchi | − 3 × `(tours en trop)^1,5` |

Une victoire vaut environ 12 800 points, une mort à l'étage 12 environ 6 500. Une partie est coupée à 51 tours sur un même étage (timeout) : elle garde les étages franchis et perd le bonus de victoire.

### Décisions sur la fitness

**Score brut plutôt que relatif.** Avec l'entraînement Medium + Hard, la fitness d'une carte était divisée par celle de la sim 013 sur cette carte (1,0 = aussi bon que la 013). Revenu au score brut le 1er décembre, à la demande de l'équipe : il se lit directement (environ 9 700 ≈ 64 % de victoires), et avec une seule carte d'entraînement il n'y a plus de barèmes à mettre à la même échelle.

**Entraînement sur Medium seulement.** Choix du 1er décembre, en même temps que le passage à un génome par classe. Easy et Hard servent de tests de généralisation : une IA qui a appris le jeu, et pas Medium, doit y garder un niveau cohérent.

**Record jugé sur 60 parties fixes.** Le « Max » d'une génération est bruité : 8 des 20 seeds d'entraînement changent à chaque génération. Le meilleur de chaque génération est rejoué sur 60 seeds fixes, et le record est la meilleure de ces validations. Voir [rapport_record_validation.md](rapport_record_validation.md).

**Réinjection du génome record.** Les 3 élites sont les meilleurs *à l'entraînement*. Le génome record pouvait en sortir sur des seeds défavorables, puis disparaître de la population : dans la sim 021, la validation du meilleur de chaque génération baissait après le record. Le génome record est maintenant ajouté à chaque génération en plus des élites, sans mutation.

**Limite de 50 tours par étage gardée.** Les 8 timeouts de la sim 019 ont été rejoués avec 200 tours max : 3 victoires seulement, pour des parties de 150 à 220 tours. La cause était le build (1 d'attaque face à une défense de 7), pas la limite. Le malus des tours en trop pousse déjà à finir vite.

## 4. Les classes et leurs skills

**Un génome par classe, choisi au lancement.** Une partie ne change jamais de classe, et chaque skill demande sa propre stratégie : le Barbarian a appris à jouer bas en PV parce que sa relance à 1 PV le rattrape. On lance une classe à la fois :

```
python test_ia/distributed_trainer.py Barbarian    # ou Witch, Ranger, PlayerBase
```

La classe est écrite dans le génome et dans les checkpoints, et relue au rejeu.

| Classe | Skill | Utilisation par le bot |
| :--- | :--- | :--- |
| PlayerBase, Paladin | aucun | – |
| Ranger | un dé en portée au lieu du move, une fois par étage | options de dés en plus, planifiées comme les autres |
| Witch | relance des 3 dés, une fois par étage | Monte-Carlo |
| Barbarian | relance des 3 dés à exactement 1 PV, une fois par tour | Monte-Carlo |

**Relance décidée par Monte-Carlo.** La relance est comparée au meilleur tour avec les dés actuels. Sa valeur est la moyenne des meilleurs tours sur 4 tirages simulés, chacun planifié en entier. Le hasard des tirages simulés est séparé de celui de la partie. Deux raccourcis évitent les tirages : on garde les dés s'ils vident la salle (aucune relance ne fait mieux), et on relance s'ils mènent à une mort assurée (aucune relance ne fait pire).

Les autres options étaient un seuil appris (peu fiable, car l'échelle des notes change d'une salle à l'autre) et une espérance exacte sur les 56 combinaisons de dés (trop chère avec la planification complète).

**Coût.** Le Monte-Carlo coûte environ 5 tours normaux. La Witch le fait à peu près une fois par étage. Le Barbarian le refait à chaque tour passé à 1 PV, d'où des générations plus longues (55 à 90 s contre environ 40 s).

## 5. Idées écartées

| Idée | Pourquoi |
| :--- | :--- |
| Poids par type de monstre | l'IA apprendrait la carte, pas le jeu |
| Limite de tours différente selon l'étage | même problème : un réglage à la main par étage de Medium |
| Classe en « one-hot » dans le vecteur | constante entre les options comparées, donc sans effet |
| Chance de percer le monstre le plus défensif | redondante avec `attaque / 6` (§ 2) |
| Features « pire monstre » pour la portée et le move | même redondance : la portée max à venir est fixe, l'écart revient à `player.range` |
| Entraîner les 4 classes en même temps | elles se partagent les machines : chacune va environ 4 fois moins vite |

## 6. Résultats

Mesures sur les mêmes 2 lots de 200 seeds Medium (`party_simulator`), puis 200 parties sur Easy et Hard.

| Simulation | Classe | Vecteur | Medium | Timeouts | Easy | Hard |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| 013 | PlayerBase | sans skill | 41 % (300 parties) | – | 100 % | 0 % (morts étages 2 à 4) |
| 019, gén. 53 | Barbarian | + skill | 54 % / 55 % | 17 | – | – |
| 020, gén. 34 | Barbarian | + durée pour tuer le plus défensif | 60 % / 68 % | 12 | 100 % | 0 % |
| **020, gén. 76** | Barbarian | idem | **72 % / 72 %** | **0** | 100 % | 0 % (45 % atteignent l'étage 5) |

Sims avec la durée moyenne des étages restants, 1er lot de 200 seeds Medium :

| Simulation | Classe | Réinjection | Medium | Timeouts | Morts à l'étage 12 |
| :--- | :--- | :---: | :---: | :---: | :---: |
| 021, gén. 45 | Barbarian | non | 38 % | 5 | 26 % |
| **022, gén. 66** | **Witch** | non | **70 %** | 3 | 14 % |
| 023, gén. 38 | Barbarian | oui | 48,5 % | 3 | 30 % |
| 024, gén. 92 | PlayerBase | oui | 41 % | 7 | 18 % |
| 025, gén. 91 | Ranger | oui | 43,5 % | 12 (étage 3) | 21 % |
| 026, gén. 86 | PlayerBase | oui, + dégâts des étages restants | 38,5 % | 8 | 30 % |
| 027, gén. 89 | Ranger | idem 026 | 40,5 % | 1 | 28 % |
| **028, gén. 92** | **Ranger** | idem 026, + skill du Ranger | **46,5 %** | 12 | – |

- **La réinjection est gardée.** La 023 fait 10 points de plus que la 021, avec les mêmes features (la 022 a démarré avant la réinjection : ses 70 % sont obtenus sans). Leur écart avec la 020 vient du changement de feature, pas de la réinjection.
- **PlayerBase n'a pas progressé** (41 %, comme la 013), et le **Ranger ne prend jamais de portée**. Les deux sont relancés avec les dégâts des étages restants.

**Ce qui fait encore perdre la sim 020 (gén. 76).** Sur 56 défaites du 1er lot :
- **Étage 6 (19 morts) :** il arrive à 1 PV dans 12 cas, avec 1 d'attaque face à 3 monstres. Il joue bas en PV pendant les étages 1 à 6 et ne monte l'attaque qu'à partir de l'étage 7.
- **Étage 2 (17 morts) :** il arrive avec 1 d'attaque face à 2 monstres en défense 4. Il ne perce que dans 27 % des tours.
- **Étage 12 (5 morts) :** il n'y a jamais de case hors de portée (monstres en move 5 et portée 5). C'est une course aux dégâts, perdue aux dés.

## 7. Le bot dans le jeu

- Le bot (`ocd_lib/ai`) prend **exactement** les mêmes décisions que l'entraînement. Vérifié en jouant les mêmes seeds avec le trainer et avec le bot du jeu : parties identiques, relances comprises, en Barbarian, Ranger et Witch.
- `Genome.for_player` choisit le génome de la classe du joueur : sim 020 pour le Barbarian, 022 pour la Witch, 028 pour le Ranger, 013 pour PlayerBase et le Paladin (sans skill). Chaque génome garde son propre vecteur (`features` du fichier) : le bot reconstruit le bon, il n'y a pas besoin d'aligner les vecteurs. Vérifié pour la 022 et la 028 : 20 parties identiques entre le bot du jeu et l'entraînement (code du commit de la sim). Pour ajouter une classe : copier son `best_genome.json` dans `ocd_lib/src/ocd_lib/ai/genomes/` et l'ajouter à `Genome.PLAYER_FILES`.
- Le mode spectateur accepte tous les personnages et toutes les difficultés.

## 8. Le multijoueur (duo)

**Branche :** `feat/ia/multijoueur` | **Fichiers :** `test_ia/duo.py`, `ocd_lib/managers/CoopTurn.py`, `ocd_app/services/LocalCoopGameManagerService.py`

**Un vecteur et des génomes à part.** Le duo a son propre vecteur (52 poids, réglage `duo` écrit dans le génome) et ses propres génomes, un par classe. Les génomes solo ne changent pas. Les cartes twoPlayer ont des monstres plus forts et plus nombreux (Orc en défense 7 dès l'étage 3 en Medium).

**Entraînement IA-IA seulement, sans API.** Les parties sont jouées avec `ocd_lib`, en local ou sur les workers SSH, comme en solo. `CoopTurn` reprend l'ordre des tours du serveur de jeu sans réseau : les deux joueurs lancent, puis assignent, le joueur 1 joue, puis le joueur 2, puis les monstres ; un joueur mort passe ses tours jusqu'au soin du niveau suivant. Les décisions sont celles du bot du jeu (`ocd_lib.ai`), seul à calculer les features duo : le génome entraîné joue exactement comme dans l'application.

```
python test_ia/distributed_trainer_duo.py Barbarian    # ou Witch, Ranger, PlayerBase
```

Les simulations duo sont rangées dans `simulations/duo/` (`simulation_001`, `simulation_002`...), à part des simulations solo (`simulations/simulation_0xx`).

**Fitness mixte.** La fitness d'une seed est la moyenne de deux parties :

| Partie | Joueur 1 | Joueur 2 | Ce qu'elle mesure |
| :--- | :--- | :--- | :--- |
| Self-play | génome entraîné | génome entraîné | « 2 IA » |
| Mixte | génome solo de sa classe, tirée au hasard par seed | génome entraîné | « joueur + IA » : un partenaire qui ne se coordonne pas, à la place d'un humain |

Le score est celui de l'équipe : étages franchis ensemble, monstres tués et dégâts des deux joueurs, PV restants de l'équipe.

**Population de 60 en duo** (90 en solo) : une génération duo joue 2 parties à deux bots par seed. Avec 90 génomes, une génération prenait environ 70 s sur la A10 et la C21, contre environ 20 s en solo.

### Les features duo

Même règle qu'en solo : une feature ne sert que si elle change entre les options comparées pendant le tour du joueur. Ce qui change vraiment à deux : **chaque monstre cible le joueur le plus proche**, donc la position du joueur décide qui prend les coups. Les stats du partenaire, elles, sont les mêmes pour toutes les options : inutiles telles quelles.

| Feature | Poids | Pourquoi |
| :--- | :---: | :--- |
| Partenaire vivant, PV du partenaire | 2 | lus après la riposte : ils varient avec la position du joueur (prendre les monstres sur soi ou non), le poids apprend à protéger ou à laisser encaisser |
| Distance au partenaire | 1 | trajet réel : rester groupé ou diviser les monstres |
| Monstres que le partenaire peut frapper et percer | 1 | à sa portée, et attaque + dé moyen >= défense : tuer ce que le partenaire ne peut pas tuer, plutôt que viser les mêmes |
| Chance que l'équipe perce le prochain monstre (récompense) | 1 | la meilleure des deux : un point d'attaque compte moins si le partenaire perce déjà, et devient vital s'il ne perce pas. Les stats brutes du partenaire, elles, seraient inutiles : elles sont les mêmes pour toutes mes options |

**Les features solo gardent leur sens** (réglage `menace_totale_duo`, sims duo 010 et suivantes) : le duo ajoute les siennes sans toucher aux autres, et un génome solo joue en duo comme en solo. Les premiers génomes duo (sims duo 001 à 009) avaient deux features changées, retirées après l'analyse de 100 parties à deux (mêmes seeds Medium, génome 013 sur les deux sièges) :

| Génome 013 joué à deux | Victoires | Étage moyen |
| :--- | :---: | :---: |
| features solo | **15 %** | 5,2 |
| + menace ciblée et charge partagée | 6 % | 4,5 |
| + menace ciblée seule | 6 % | 4,5 |

- **Menace ciblée : retirée.** La menace ne comptait que les monstres dont le joueur est le plus proche. Chaque joueur se croyait à l'abri derrière son partenaire, qui bouge ensuite ou a déjà bougé : les monstres changent de cible.
- **Charge partagée : retirée.** Les prévisions d'étage divisaient les monstres entre les joueurs. Sans effet mesuré sur les choix, et fausse : un monstre frappe le joueur le plus proche, l'un des deux prend presque tout (264 coups contre 135 à l'étage 1).

### Le départ depuis le solo

**La population de départ est reprise du solo** (`duo.population_depart_duo`). Parti de poids aléatoires, le duo n'apprenait pas les bases : la sim duo 007 gagne 1 % des parties en self-play, contre 15 % pour le génome 013 joué deux fois. Elle prenait une stat à 1 ou 2 PV (46 fois sur 100 parties, jamais pour la 013) et l'attaque après l'étage 1 (194 fois sur 200, quand la 013 prend la défense).

- **Toute la population est reprise**, pas seulement son meilleur génome : le record et les meilleurs de la génération 100 de la simulation solo de la classe (013, 020, 022, 028) forment 75 % de la population, le reste est aléatoire. 90 génomes différents : pas de consanguinité au départ, et les immigrants et le mode stagnation gardent la diversité ensuite.
- **Les poids que le solo n'a pas sont aléatoires** (partenaire, chance de percer de l'équipe, et pour la 013 les blocs ajoutés depuis), à l'échelle des poids recopiés : tirés entre -1 et 1, ils écraseraient ce que le génome a appris. `level_progress` (013) est retiré : il est le même pour toutes les options d'un tour.
- **Vérifié :** la 013 recopiée, poids ajoutés à 0, joue les mêmes parties que la 013 (99 sur 100, la dernière diffère par un arrondi). La sim 026 aurait demandé moins de poids aléatoires, mais elle ne gagne que 2 % des parties à deux.

### Le bot partenaire dans le jeu

New Game (solo) : le bouton **Add bot** ajoute un joueur 2 joué par l'IA, avec son personnage ; **Player : Human / AI** choisit qui joue le joueur 1. Les quatre combinaisons marchent : solo, IA seule, joueur + bot, 2 IA. La partie se joue sur les cartes twoPlayer, avec le génome duo de chaque classe (`Genome.DUO_PLAYER_FILES`), ou son génome solo tant qu'il n'y en a pas. Pour l'écran, le bot partenaire est un joueur distant dont les actions arrivent une par une ; une partie avec un bot partenaire n'est pas sauvegardée.
