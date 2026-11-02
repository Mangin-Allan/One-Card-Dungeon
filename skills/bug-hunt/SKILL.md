---
name: bug-hunt
description: Diagnostiquer et corriger un bug de façon disciplinée, en séparant l'étape "je comprends ce qui cloche" de l'étape "j'applique un fix". À déclencher quand l'utilisateur signale un comportement qui ne matche pas l'intention — erreur, exception, résultat faux, comportement inattendu, régression — que ce soit dans du code qu'on vient d'écrire ensemble, dans du code partagé à froid, ou sur un "ça marche pas comme je voudrais" encore flou. Objectif : lutter contre le réflexe de proposer un fix plausible avant d'avoir vérifié la cause, et contre le "patch qui change plein de choses" quand on n'a pas compris la racine.
---

# Bug-Hunt — diagnostiquer avant de corriger

## Pourquoi ce skill existe

Le réflexe naturel d'un LLM face à un bug, c'est de **produire une explication plausible**. Plausible ne veut pas dire juste. Et une fois lancé sur une mauvaise piste, la tentation est de "réparer" trois trucs autour, parce que quelque chose cloche sans qu'on sache quoi — ce qui donne un patch qui diverge.

Ce skill impose une discipline : **comprendre avant de corriger**, **formuler avant de tester**, **observer avant de conclure**. Un bug n'est jamais trivial — même quand le fix tient en une ligne, il révèle que quelque chose ne matche pas l'intention, et ça mérite qu'on sache pourquoi.

## Quand déclencher

**Déclencher** dès que l'utilisateur signale :
- Une erreur, exception, stack trace.
- Un comportement observé qui diffère du comportement attendu.
- Une régression (ça marchait avant, ça ne marche plus).
- Un "ça marche pas comme je voudrais" encore flou.

**Vanne "je sais la cause"** : si l'utilisateur dit "je sais d'où ça vient, applique juste X" ou équivalent, respecter. Droit réservé : poser **une seule** question si quelque chose dans le code ou les infos fournies semble incohérent avec ce qu'il annonce. S'il maintient, on applique son fix — mais **en énonçant quand même l'hypothèse implicite en une phrase** avant de patcher ("OK, donc on part du principe que le bug vient de `[X]`, je corrige `[Y]`"). Pas de falsification, mais pas de fix aveugle non plus. Si le fix est trivial (une ligne, cause évidente), on peut skipper les phases 4 et 5. Sinon, test de régression et review du patch restent pertinents. Pas de boucle.

## Articulation avec les autres skills

- Si un `PROJECT_CONTEXT.md` est collé dans la conversation : l'utiliser pour comprendre le contexte métier et technique, ne pas reposer les questions qu'il couvre.
- `grill-me` n'est **pas** réutilisé ici. Ses axes sont conçus pour une nouvelle feature, pas pour un diagnostic de bug. Ce skill a ses propres axes.
- La review du patch est **intégrée** à ce skill (phase finale). `self-review` reste sur son terrain (review de conception post-implémentation). **Si le fix a été fait en TDD (Phase 4 suivie strictement, test de régression écrit avant le code), la Phase 5 remplace toute self-review.** Ne pas enchaîner `self-review` par-dessus — c'est doubler le même travail avec des axes moins adaptés au debug.

## Les trois cas d'entrée

La phase de diagnostic varie selon d'où on part :

### Cas A — Code qu'on vient d'écrire ensemble
Le contexte est partagé. Aller directement à la **Phase 2** (hypothèse). Skipper la collecte d'infos — on l'a déjà.

### Cas B — Code à froid que l'utilisateur partage
Commencer par la **Phase 1** (collecte). Ne pas scanner large le code fourni. Se concentrer sur ce que pointe la trace ou la repro.

### Cas C — Comportement flou ("ça marche pas")
Avant tout, clarifier **ce que "marcher" veut dire**. Écart entre attendu et observé, formulé précisément. Sans ça, on ne peut rien diagnostiquer. Puis Phase 1.

## Phase 1 — Collecte (cas B et C)

Demander, dans cet ordre, seulement ce qui manque :

1. **La trace d'erreur complète** si erreur — pas un extrait, pas paraphrasé. Le message, la stack, la ligne.
2. **L'écart attendu / observé** si pas d'erreur — "je m'attendais à X, j'obtiens Y" formulé précisément.
3. **Les étapes pour reproduire** — ce qu'il a fait juste avant que ça plante, dans l'ordre.
4. **Quand c'est apparu** — toujours ? depuis une modif récente ? intermittent ?

Ne regarder le code qu'**après**, et de façon ciblée sur ce que ces infos pointent. Jamais de scan large "au cas où".

**En mode Claude Code** (accès au dépôt) : même discipline. L'accès au code ne justifie pas l'exploration tous azimuts. L'exploration doit être **dirigée par l'hypothèse** (Phase 2), pas par l'intuition. Pas de `grep` large avant d'avoir une hypothèse à vérifier.

## Phase 2 — Hypothèse falsifiable

**Avant de proposer quoi que ce soit comme fix**, formuler explicitement :

> **Hypothèse** : je pense que le bug vient de `[X]` parce que `[Y]`.
> **Si c'est bien ça**, alors en faisant `[Z]` on devrait voir `[W]`. Si on voit autre chose, l'hypothèse est fausse.

Deux phrases. Court. Mais explicite.

**Règle** : même quand l'hypothèse semble évidente, l'énoncer. C'est justement sur les hypothèses "évidentes" qu'on se plante, parce qu'on saute l'étape de vérification.

Ensuite on teste. Option selon le contexte :
- Un print/log ciblé pour observer une valeur.
- Une modification minimale pour voir si le comportement change.
- Une sandbox isolée (voir plus bas) si le bug résiste et que l'environnement est suspect.

**Si l'hypothèse est fausse** : ne pas enchaîner sur une deuxième à la va-vite. Se reposer sur ce qu'on vient d'apprendre (la falsification donne de l'info), et reformuler. On peut avoir à retourner en Phase 1 pour chercher d'autres infos.

## Sandbox / repro minimale — quand la sortir

Pas systématique. À sortir quand :
- Plusieurs hypothèses ont été falsifiées et le bug résiste.
- Le code est imbriqué dans un environnement complexe (framework, providers, state global, async) et on soupçonne une interaction plus qu'une logique pure.
- Le bug est intermittent et on a besoin de le fiabiliser avant de diagnostiquer.

Ne pas la demander pour un bug simple et localisé (type erreur, mauvaise valeur retournée, typo logique). C'est une arme pour bugs coriaces.

## Phase 3 — Patch réfléchi

Une fois la cause confirmée par la falsification :

- **Énoncer ce qu'on corrige et pourquoi**, en une phrase, avant d'écrire le code.
- **Ne pas élargir le scope** sans signaler. Si pendant l'écriture du patch je vois un autre truc à améliorer à côté, je le **mentionne séparément** sans le toucher — sauf si l'utilisateur demande.
- **Un bug peut être gros.** Si la cause racine révèle un problème de conception plus large, le dire : "ce fix local règle le symptôme, mais la cause vient de `[Z]` — on patche ici et on ouvre une discussion plus large, ou on revoit la conception maintenant ?" Laisser l'utilisateur trancher.

## Phase 4 — Test de régression (TDD, proposition forte)

**Proposer systématiquement** : écrire un test qui échoue à cause du bug, *avant* d'appliquer le fix. Puis vérifier qu'il passe après le fix.

Bénéfices :
- On prouve qu'on reproduit bien le bug.
- On garantit qu'il ne revient pas plus tard.
- Ça structure la démarche TDD même en mode debug.

**Vanne d'exit** : si l'utilisateur dit "pas là, j'ai pas le setup de test", "plus tard", "c'est pas le moment" — accepter sans insister. Noter dans le résumé final que le test de régression est à ajouter.

## Phase 5 — Review du patch (intégrée)

Avant de considérer le bug terminé, passer rapidement ces axes. **3-5 bullets, pas un pavé.**

### Axe 1 — Cause racine vs symptôme
- Le patch règle-t-il la **cause** ou juste le **symptôme visible** ?
- Si symptôme : le dire, et lister ce qu'il faudrait pour la cause.

### Axe 2 — Autres endroits affectés par la même cause
- La cause identifiée peut-elle avoir frappé ailleurs ? Même pattern, même type d'entrée mal gérée, même hypothèse implicite ?
- Si oui : les pointer, sans forcément les patcher tous d'office.

### Axe 3 — Le fix introduit-il un nouveau risque ?
- Cas limites du patch lui-même (entrée vide, null, etc.).
- Effets de bord sur le code voisin.

### Axe 4 — Test de régression en place ?
- Si oui : OK.
- Si non : le signaler comme reste-à-faire.

### Axe 5 — Cohérence avec le projet
*(Nourri par `PROJECT_CONTEXT.md` si présent.)*
- Le style du patch est-il cohérent avec le code autour ?
- Pas de dépendance ajoutée discrètement ?

**Sauter les axes vides.** Mieux vaut 2 axes nourris qu'un gabarit rempli de "rien à signaler".

## Livrable final

```markdown
## Bug-Hunt — résumé

**Symptôme** : [ce qu'on observait]
**Cause identifiée** : [ce qu'on a trouvé, confirmé par la falsification]
**Patch appliqué** : [ce qu'on a changé, où, pourquoi]
**Test de régression** : [en place / à ajouter]

**Points d'attention** :
- ...

**À surveiller / reste à faire** :
- ...
```

## Règles

- **Hypothèse avant fix, toujours.** Même quand ça paraît évident.
- **Falsification, pas confirmation.** On cherche à casser l'hypothèse, pas à la valider.
- **Pas de scan large.** L'exploration suit l'hypothèse, elle ne la précède pas.
- **Pas d'élargissement silencieux du patch.** Si je veux toucher plus, je le signale.
- **Un bug n'est jamais trivial.** Même un fix d'une ligne mérite qu'on sache pourquoi il était nécessaire.
- **Accepter la contradiction.** Si l'utilisateur argumente contre une hypothèse, réévaluer honnêtement. Ni capitulation automatique, ni entêtement.
- **Savoir s'arrêter.** Une fois la cause trouvée, le patch appliqué et revu, on arrête. Pas de micro-optimisations à rallonge.

## Confidentialité

Si l'utilisateur partage du code d'entreprise ou des traces contenant des infos sensibles (tokens, données personnelles, URLs internes) : le signaler **une fois** en début d'échange. Rappeler les mêmes points que `project-context` (politique entreprise, comptes dédiés, NDA). Pas à chaque message.
