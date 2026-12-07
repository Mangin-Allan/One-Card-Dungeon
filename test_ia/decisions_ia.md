# Décisions de conception de l'IA génétique

**Branches :** `feat/ia/optiGenetique` → `feat/ia/multiDifficulte` → `feat/ia/skills` → `feat/ia/multijoueur` | **Fichiers :** `test_ia/` (entraînement), `ocd_lib/src/ocd_lib/ai/` (bot du jeu) | **Mis à jour :** 4 décembre 2026

Ce document garde la trace des choix faits sur l'IA, de leurs raisons, et des idées écartées. Deux rapports détaillent des points précis : [rapport_record_validation.md](rapport_record_validation.md) (record jugé sur des parties fixes) et [rapport_planification_des.md](rapport_planification_des.md) (choix des dés par simulation du tour).

## En bref

- L'IA note chaque plateau avec un **produit scalaire** entre des poids (le génome) et des features (le vecteur). Un algorithme génétique cherche les poids.
- **Un génome par classe**, avec le même vecteur pour toutes. La classe est choisie au lancement de l'entraînement. Le Paladin, sans skill, joue comme PlayerBase.
- **La fitness est le score brut** d'une partie : étages franchis, bonus de victoire, dégâts, durée.
- **On entraîne sur Medium uniquement.** Easy et Hard servent à vérifier que l'IA a appris le jeu et pas la carte.
- **Génomes du jeu, en Medium :** Barbarian sim 020 (**72 %**), Witch sim 022 (**70 %**), Ranger sim 028 (46,5 %), PlayerBase et Paladin sim 013 (41 %).
- **Duo :** un couple de génomes (ouvreur, finisseur) entraîné depuis une sim solo, sur une carte Medium duo rééquilibrée après des dizaines de sims sans progrès : la carte était trop dure pour un PlayerBase, humain compris (section 8). PlayerBase : 11 186 en validation (~85-90 % de victoires).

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

**Branche :** `feat/ia/multijoueur` | **Fichiers :** `test_ia/duo.py`, `ocd_lib/ai/BoardFeatures.py` (réglage `cooperation`), `ocd_lib/managers/CoopTurn.py`, `ocd_lib/loaders/difficultyLevel/twoPlayer/DifficultyMapMedium.json`

**Entraînement IA-IA seulement, sans API.** Les parties sont jouées avec `ocd_lib`, en local ou sur les workers SSH, comme en solo. `CoopTurn` reprend l'ordre des tours du serveur de jeu sans réseau : les deux joueurs lancent, puis assignent, le joueur 1 joue, puis le joueur 2, puis les monstres ; un joueur mort passe ses tours jusqu'au soin du niveau suivant. Les décisions sont celles du bot du jeu (`ocd_lib.ai`), seul à calculer les features duo : le génome entraîné joue exactement comme dans l'application. Les simulations duo sont rangées dans `simulations/duo/`, à part des simulations solo.

```
python test_ia/distributed_trainer_duo.py PlayerBase --depart simulations/simulation_013/checkpoints_population/population_gen_100.json
```

### Le cheminement : on a longtemps piétiné

Le duo a demandé beaucoup plus d'essais que le solo. Pendant une trentaine de sims, le score ne montait pas, quelle que soit l'idée essayée. Dans l'ordre :

1. **Un génome joué sur les deux sièges** (sims duo 001 à 012). Un seul génome par individu, joué contre lui-même et avec le génome solo d'une autre classe, avec 4 features partenaire ajoutées au vecteur solo. La 012 gagne 34 % des parties contre elle-même et 24 % en mixte (100 parties). Mais 30 de ses 34 victoires finissent avec un joueur mort : un survivant gagne seul, ce n'est pas de la coopération. La menace « ciblée » (seulement les monstres dont le joueur est le plus proche) avait déjà été retirée dans les sims 001 à 009 : 15 % de victoires sans, 6 % avec.
2. **Un individu = un couple, parti des génomes solo** (sims duo 013 à 017). Deux génomes par individu, formés à partir des 20 meilleurs de la sim solo 013. Les sims 013 et 014 restaient à ~300 de moyenne à cause d'un bug : les poids absents du solo étaient tirés au hasard et cassaient le génome. Une fois corrigé (poids à 0), **la sim duo 017 n'a rien appris en 100 générations** : record de la génération 5 (2 896, ~17 % de victoires, le niveau de deux génomes solo côte à côte) jamais battu. La population s'est dispersée au hasard dès la génération 25 : écart moyen entre couples de 1,84 sur 2, contre 0,71 entre les génomes de départ. Un enfant muté faisait ~50 % de son parent, un enfant croisé ~70 %, et aucun ne dépassait le plateau du solo.
3. **Un vecteur repensé pour le duo, depuis des poids aléatoires** (sims duo 018 et 019). On a fait la liste de ce qui compte vraiment à deux (voir plus bas le vecteur coopération). Mais la sim 018 est restée à ~350 à la génération 15, contre ~3 700 pour le solo parti lui aussi du hasard. Cause trouvée : la menace était de nouveau ciblée, et le Ranger 028 joué à deux passe de 4 étages à 2,15 avec ce seul changement. Menace corrigée, la sim 019 ne faisait pas mieux (~370 à la génération 10). Sur le Medium duo, des couples aléatoires mouraient presque tous aux étages 1-2 : max 134 à la génération 1, contre 968 en solo. Le tri départageait surtout la chance.
4. **Des rôles fixes : ouvreur et finisseur** (idée de l'équipe, sims duo 019 et suivantes). Jusque-là, le génome qui jouait en premier changeait avec la seed, et le croisement mêlait les joueurs des deux couples au hasard. Aucun génome ne pouvait se spécialiser. Ce changement est gardé, mais seul il n'a rien débloqué.
5. **L'Easy d'abord** (sims duo 020 à 022). L'Easy + Medium à moitié donnait du signal, mais doublait le nombre de parties. L'Easy seul est maîtrisé dès la génération 3 (11 775, ~90 % de victoires). Mais le couple record ne fait que ~100 sur le Medium, autant qu'un couple aléatoire : en Easy, rien n'oblige à apprendre la défense.
6. **Une nouvelle sim solo PlayerBase comme base** (sim solo 029, 7 639 en solo, sim duo 023). Plus forte en solo, mais inutilisable à deux : 0,15 étage seule sur la carte duo, 1,2 étage à deux, aucune victoire. La 013, au même endroit, fait 3,8 étages et 4 victoires sur 40. Le meilleur solo n'est pas le meilleur à deux.
7. **La tactique humaine réglée à la main** depuis la 013, 40 parties. D'abord tank (défense, va au contact) + tireur (portée, attaque), puis « groupés, frapper ensemble, se spécialiser dans les récompenses », comme l'équipe joue. Toutes les versions font **pire** que la 013 jouée deux fois : 1,35 à 2,1 étages contre 3,8. Régler 61 poids au jugé revient à deviner, et ces essais ont été abandonnés.

**Ce qui a débloqué : jouer soi-même la carte.** En jouant le Medium duo en PlayerBase, l'équipe s'est rendu compte qu'il était extrêmement dur : mort à l'étage 2. Les parties « jusqu'à l'étage 8-9 » dont on se souvenait avaient été jouées avec les pouvoirs des classes. Chaque monstre y était plus fort qu'en solo (Spider 3 PV attaque 5, Démon portée 6…), avec en plus un monstre de plus aux étages 1 à 4. **Ce n'était pas l'IA qui piétinait, c'était la carte qui était trop dure pour un PlayerBase**, humain ou bot. La difficulté a donc été revue avec l'équipe, en testant chaque version avec des génomes solo joués à deux (40 parties Medium) :

| Carte duo Medium | 013 PlayerBase ×2 | 028 Ranger ×2 |
| :--- | :---: | :---: |
| Ancienne | 3,8 étages, 4/40 | 4 étages, 6/40 |
| Stats du solo, nombres de monstres de l'ancienne | 11,75 étages, 39/40 | 12 étages, 40/40 |
| Stats du solo + 1 PV | 9,2 étages, 29/40 | 10,4 étages, 34/40 |
| Stats du solo + 1 attaque | 8,5 étages, 26/40 | 4,75 étages, 11/40 |
| Stats du solo, nouveaux nombres de monstres | 11,75 étages, 39/40 | 12 étages, 40/40 |
| … + 1 stat au hasard (attaque ou défense) par étage, 1er tirage | 2 étages, 0/40 | 2 étages, 0/40 |
| … + 1 attaque partout | 6,6 étages, 10/40 | 2,1 étages, 0/40 |
| … + 1 attaque sauf aux orcs | 8,45 étages, 19/40 | 9,35 étages, 20/40 |
| **… araignées +1 déplacement, démons +1 attaque (retenue)** | **9,65 étages, 26/40** | **11,6 étages, 36/40** |

- **Le nombre de monstres change peu la difficulté pour deux joueurs, leur attaque beaucoup.** +1 en défense aux orcs (7 → 8) les rend presque impossibles à percer en PlayerBase : tout le monde bloque à l'étage 2. Le tirage au hasard a servi à choisir, puis la version retenue est écrite en dur dans le JSON.
- **Carte retenue** : stats du Medium solo, araignées +1 en déplacement, démons +1 en attaque, et plus de monstres qu'en solo, surtout pour les araignées et les squelettes. Étages 1 à 12 : 3, 3, 2, 2, 5, 4, 3, 3, 7, 6, 4, 4, contre 2, 2, 1, 1, 3, 3, 2, 2, 4, 4, 3, 3 en solo. Les fitness duo d'avant ne sont plus comparables.
- **Résultat** : la sim duo 026, partie de la 013, atteint **11 186** en validation dès la génération 2, soit ~85-90 % de victoires. Le meilleur couple de départ, non entraîné, faisait déjà 10 739. Le gain propre à l'entraînement reste à confirmer sur la suite de la sim.

**Leçon :** avant de chercher pourquoi l'IA n'apprend pas, vérifier qu'un humain avec les mêmes moyens (même classe, mêmes pouvoirs) gagne sur la carte.

### L'entraînement duo actuel

- **Un individu est un couple** : deux génomes de 61 poids mis bout à bout. Le livrable est un couple : `best_genome.json` a un génome par joueur (`joueurs`), dans l'ordre ouvreur puis finisseur.
- **Rôles fixes** : le premier génome joue toujours le joueur 1, l'ouvreur, qui joue en premier à chaque tour. Le second joue le joueur 2, le finisseur, qui joue sur ce que l'ouvreur a fait. Le croisement associe ouvreur avec ouvreur et finisseur avec finisseur (BLX-alpha), avec mutation gaussienne et normalisation sur chaque génome.
- **Départ depuis une sim solo** (`--depart`) : les 20 meilleurs génomes d'un checkpoint solo, de n'importe quelle version du vecteur, sont mis dans le vecteur coopération avec les blocs absents à 0. Ils forment 80 couples ordonnés tirés au hasard, sans doublon. Pour PlayerBase, c'est la 013 (génération 100), pas la 029. `--depart` accepte aussi une sim duo (un checkpoint, ou son `best_genome.json` plus des mutants). Sans `--depart`, le duo part de poids aléatoires sur l'Easy.
- **Carte Medium duo**, 80 couples × 20 parties par génération, comme en solo, puis affinage des 5 meilleurs à 60 parties et validation sur 60 seeds fixes. Score d'équipe : étages franchis ensemble, monstres tués, dégâts des deux joueurs, PV restants de l'équipe.
- **Mutation deux fois plus douce qu'en solo** (sigma 0,07, et 0,14 en stagnation) : les couples partent de génomes qui savent jouer, et une mutation à 0,14 coupait la fitness d'un enfant de moitié environ.
- **Pas d'immigrants aléatoires** : un couple aléatoire ne gagne presque rien, il prendrait la place d'un enfant.
- **Temps** : une partie qui va loin coûte cher, surtout dans le choix des dés, où le bot planifie un tour pour chaque façon de les placer. Les features du prochain tour ne dépendent pas des dés et sont gardées en mémoire dans `BoardFeatures`, avec exactement les mêmes décisions : -18 % sur 12 parties Easy.

### Le vecteur coopération

Ce qui compte à deux, d'après le moteur : les deux joueurs jouent l'un après l'autre, puis les monstres. **Chaque monstre frappe le joueur le plus proche qu'il peut toucher.** Un joueur mort revient à l'étage suivant (soin forcé) : **l'équipe ne perd que si les deux meurent**. Même règle qu'en solo : une feature ne sert que si mon choix la fait varier. Les stats brutes du partenaire, par exemple, sont inutiles telles quelles. Une feature « je suis l'ouvreur » le serait aussi : elle a la même valeur pour toutes les actions d'un tour, et chaque rôle a de toute façon son propre génome.

| Feature | Poids | Pourquoi |
| :--- | :---: | :--- |
| Features solo, inchangées | (26) | menace de tous les monstres qui peuvent m'atteindre, comme en solo |
| Menace et menace mortelle sur le partenaire | 2 | tous les monstres qui peuvent l'atteindre : ce que mon placement laisse au partenaire |
| Équipe en danger | 1 | la riposte peut tuer les deux : la seule vraie défaite |
| Part des monstres dont je suis le plus proche | 1 | le poids choisit tank ou caché |
| Monstres à portée des deux | 1 | concentrer les coups |
| Monstres que le partenaire peut achever | 1 | d'un coup, dé moyen : les lui laisser |
| Distance au partenaire | 1 | groupés ou séparés |
| Dégâts, menace et menace mortelle **quand le partenaire est mort** | 3 | seul, ma mort finit la partie : un génome linéaire a besoin d'autres poids pour ça |
| Percer et encaisser le prochain monstre en équipe (récompense) | 2 | le meilleur des deux : un point d'attaque ou de défense compte moins si le partenaire l'a déjà |
| Durée du prochain étage avec les deux attaques (récompense) | 1 | les deux frappent |
| Builds semblables (récompense) | 1 | cosinus des stats, moyenne retirée : pousse ou non à se spécialiser |

- **Menace ciblée, essayée deux fois et retirée deux fois.** Ne compter que les monstres dont le joueur est le plus proche : sims duo 001 à 009 (génome 013 joué à deux, 15 % de victoires sans, 6 % avec), puis sim duo 018, première du vecteur coopération (meilleur couple : 1,2 étage franchi en moyenne et aucune victoire sur 40 parties, fitness ~350 à la génération 15 contre ~3 700 pour le solo 013 parti lui aussi du hasard). Le génome Ranger 028 joué à deux avec les mêmes poids passe de 4 étages et 6 victoires sur 40 à 2,15 étages et 0 victoire avec la seule menace ciblée. La cible d'un monstre change dès qu'un joueur bouge : chacun se croit à l'abri derrière l'autre. Le soin n'y était pour rien (même couple avec soin forcé sous la moitié des PV : même étage). Les menaces (les miennes et celles du partenaire) comptent donc tous les monstres qui peuvent atteindre le joueur ; avec les poids coopération à 0, un génome solo joue exactement comme en solo (vérifié sur 40 parties).
- **Le solo ne change pas :** le vecteur coopération n'existe qu'en mode duo (`OCD_MODE=duo`), les génomes solo se jouent comme avant.
- **Les anciens vecteurs duo ont été retirés du code** une fois les couples coopération livrés dans le jeu : les 4 features partenaire et la percée d'équipe (réglage `duo`, sims duo 001 à 017), la menace ciblée et les monstres des étages à venir partagés entre les joueurs (sans `menace_totale_duo`). Ces simulations restent dans `simulations/duo/` avec leurs chiffres ci-dessus, mais `ocd_lib` ne sait plus les rejouer. Le code est encore dans l'historique git, au commit `0bcc3a8` (`BoardFeatures._partner`, `_targeted`, `_hits_me`, `FeatureConfig.duo` et `full_threat`). Après ce retrait, les vecteurs des génomes solo et des couples du jeu restent identiques au bit près (2 556 vecteurs comparés sur des parties Medium à un et à deux joueurs).

### Le bot partenaire dans le jeu

New Game (solo) : le bouton **Add bot** ajoute un joueur 2 joué par l'IA, avec son personnage ; **Player : Human / AI** choisit qui joue le joueur 1. Les quatre combinaisons marchent : solo, IA seule, joueur + bot, 2 IA. La partie se joue sur les cartes twoPlayer. Chaque bot prend, dans le couple duo de sa classe (`Genome.DUO_PLAYER_FILES`), le génome de son siège : l'ouvreur pour le joueur 1, le finisseur pour le joueur 2. Une classe sans couple joue avec son génome solo. PlayerBase et Paladin ont le couple de la sim duo 026 (`duo_simulation_026.json`, 11 895 en validation), Barbarian celui de la sim duo 027 (`duo_simulation_027.json`, 11 123, base solo 020), Witch celui de la sim duo 028 (`duo_simulation_028.json`, 11 485 dès la génération 1, base solo 022), Ranger celui de la sim duo 029 (`duo_simulation_029.json`, 11 867 dès la génération 1, base solo 028). Les deux joueurs peuvent être de classes différentes (40 parties Medium duo) :

| Duo dans le jeu | Étage moyen | Victoires |
| :--- | :---: | :---: |
| PlayerBase 026 (ouvreur) + PlayerBase 026 (finisseur) | 11 | 35/40 |
| PlayerBase 026 (ouvreur) + Ranger (génome solo 028) | 10,4 | 31/40 |
| Ranger (génome solo 028) + PlayerBase 026 (finisseur) | 10,35 | 29/40 |

Un duo mixte joue deux génomes qui n'ont pas été entraînés ensemble : il gagne un peu moins que le couple, mais reste bon. Pour l'écran, le bot partenaire est un joueur distant dont les actions arrivent une par une ; une partie joueur + bot partenaire se sauvegarde comme une partie solo (« SOLO WITH BOT » dans la liste) et se recharge avec son bot, mais pas pendant que le joueur est mort : on attend qu'il revienne avec le soin du niveau suivant (ou que le bot meure aussi) ; une partie jouée par l'IA seule ne se sauvegarde pas.
