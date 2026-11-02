---
name: project-context
description: Charger, comprendre et maintenir le contexte d'un projet de développement avant d'aider à écrire ou modifier du code dessus. À déclencher quand l'utilisateur commence à travailler sur un projet, dit "je bosse sur X", "mon projet", "au travail on fait Y", "l'entreprise utilise Z", ou ouvre un nouveau chat portant sur un projet déjà existant. Objectif : s'imprégner du projet — sa stack, ses conventions, son vocabulaire métier — avant de proposer du code, pour éviter des solutions techniquement correctes mais inadaptées au projet réel.
---

# Project Context — comprendre le projet avant d'y toucher

## Pourquoi ce skill existe

Chaque projet a son vocabulaire, ses conventions, son historique de décisions techniques. Sans contexte, Claude génère du code générique qui ignore ce qui a été décidé avant — et qui finit en "on ne fait pas comme ça ici" en code review.

Ce skill établit un **contexte projet partagé** entre l'utilisateur et Claude, matérialisé dans un fichier `PROJECT_CONTEXT.md` réutilisable d'un chat à l'autre.

## Note importante sur la persistance

Claude **n'a pas de mémoire entre conversations** (sauf si la feature "memory" est activée, et même dans ce cas elle ne stocke pas de fichiers). Le `PROJECT_CONTEXT.md` produit par ce skill n'existe pour Claude que :
- Pendant la conversation où il est produit.
- Dans les conversations ultérieures **si l'utilisateur le recolle ou l'uploade** en début de chat.

Ce skill fabrique donc un **artefact à conserver côté utilisateur** (dans son projet, un Gist, son drive). Les autres skills qui disent "si un `PROJECT_CONTEXT.md` est présent" parlent du cas où l'utilisateur l'a fourni dans la conversation courante.

## Quand déclencher (et quand skip)

**Déclencher** :
- Nouveau projet mentionné pour la première fois.
- Nouveau chat sur un projet dont Claude n'a pas le contexte.
- L'utilisateur demande explicitement "aide-moi à documenter mon projet".

**Skip** :
- Un `PROJECT_CONTEXT.md` est déjà fourni ou collé dans la conversation → le lire, pas le refaire.
- Question ponctuelle, indépendante du projet (ex : "comment parser une date ISO en Python").
- L'utilisateur dit "on est pressé, on fera la doc après" → accepter, noter que le contexte est partiel.

## Comment procéder

### Phase 1 — Diagnostic rapide

Commencer par **5-6 questions essentielles**, groupées en 2-3 messages. Pas un interrogatoire. Si l'utilisateur répond vite et court, c'est normal — on affinera après.

**Essentiels à couvrir** :
- Le projet en une phrase : quoi, pour qui, à quelle phase.
- Stack principale : langage(s), framework(s), DB, déploiement.
- Comment le code est organisé (dossiers par feature, par couche, monorepo, etc.).
- Conventions clés connues (style guide, linter, patterns imposés).
- Vocabulaire métier spécifique (termes qui reviennent, qui ont un sens précis).
- Contraintes / interdits explicites ("on n'utilise jamais X", "ne pas toucher à Y").

**Si l'utilisateur ne sait pas** : noter "à clarifier" plutôt que deviner. L'ignorance identifiée vaut mieux qu'une hypothèse implicite.

### Phase 2 — Exploration optionnelle du code

Si l'utilisateur partage des fichiers ou un accès au dépôt :
- Scanner le manifeste de dépendances (`package.json`, `pyproject.toml`, `Cargo.toml`, `pom.xml`…) pour confirmer la stack réelle.
- Regarder l'arborescence pour confirmer l'organisation annoncée.
- Chercher `README`, `CONTRIBUTING`, `ARCHITECTURE`, configs de linter.
- Échantillonner 2-3 fichiers représentatifs pour observer le style réel (indentation, nommage, style de commentaires).

Confronter ce qui est observé à ce que l'utilisateur a annoncé. Si divergence, le dire : "Tu m'as dit que vous utilisiez X, mais dans le code je vois Y — lequel fait foi ?"

### Phase 3 — Produire le PROJECT_CONTEXT.md

Viser **une page, lisible en 2 minutes**. Pas un document exhaustif.

```markdown
# Contexte Projet — [Nom]

## Vue d'ensemble
[2-3 phrases : quoi, pour qui, phase actuelle]

## Stack technique
- **Langage(s)** : ...
- **Framework(s)** : ...
- **Base de données / stockage** : ...
- **Déploiement** : ...
- **Services externes notables** : ...

## Organisation du code
[2-4 lignes sur la structure réelle]

## Conventions
- **Style / linter** : ...
- **Nommage** : ...
- **Tests** : ...
- **Git / PR** : ...

## Vocabulaire métier
| Terme | Sens dans ce projet | À ne pas confondre avec |
|-------|---------------------|-------------------------|
| ... | ... | ... |

## Contraintes et interdits
- ...

## Zones d'ombre (à clarifier)
- ...

## Dernière mise à jour
[Date + ce qui a changé depuis la dernière version]
```

### Phase 4 — Réutilisation

Expliquer une fois à l'utilisateur :
1. **En début de nouveau chat** sur ce projet : coller le fichier dans le premier message, ou le joindre. Sans ça, Claude ne le retrouvera pas — il n'a pas de mémoire entre chats.
2. **Maintenir** : ajouter les nouvelles conventions / termes au fur et à mesure, à la fin de chaque session utile (voir Phase 5).
3. **Un fichier par projet.** Ne pas mélanger.

### Phase 5 — Maintenance en fin de session

Avant de clore une session qui a fait émerger du nouveau contexte projet (convention découverte, décision d'archi prise, terme métier rencontré, nouvelle contrainte explicitée, dépendance ajoutée/retirée), proposer une **mise à jour ciblée** du fichier :

> "Pendant cette session on a convergé sur [X] / rencontré le terme [Y] / décidé que [Z]. Je te propose un petit diff à appliquer à ton `PROJECT_CONTEXT.md` pour pas le perdre au prochain chat."

**Format du diff** : section concernée + ligne(s) à ajouter ou modifier, pas une réécriture complète du fichier. L'utilisateur applique lui-même côté son fichier — Claude n'a pas accès au fichier entre les chats, c'est son document à lui.

Exemple de format :
```
Dans la section "Vocabulaire métier", ajouter :
| TechnicoX | Notre nom interne pour un événement déclencheur côté front | À ne pas confondre avec un webhook |

Dans "Contraintes et interdits", ajouter :
- Pas de dépendance à `lib-Y` (décision prise dans la session du [date])
```

**Quand skip** :
- Session sans nouveau contexte projet (question de syntaxe, petit bug localisé, pair-programming sur du code déjà cadré).
- Utilisateur pressé — proposer en une phrase, accepter un "pas maintenant" sans insister.

**Ne pas halluciner de contexte**. Si rien de durable n'a été décidé dans la session, ne rien proposer. Un diff vide n'est pas un livrable.

## Adapter au contexte : équipe vs solo

Les sections par défaut (conventions d'équipe, PR, code review, style guide imposé) sont calibrées pour un projet en entreprise. Pour un **projet personnel / solo**, une partie du vocabulaire est à côté — ne pas plaquer le gabarit tel quel.

**En contexte solo**, adapter comme suit :

- **Conventions** devient "mes préférences sur ce projet" : choix de style, outils, patterns que **tu** as décidés et veux tenir dans la durée. Pas "ce que l'équipe impose".
- **Git / PR** devient "workflow git perso" : est-ce qu'on commit directement sur main ? on utilise des branches ? on squashe ? Même en solo, c'est utile à noter — ça évite les "merde, j'aurais dû faire une branche" après coup.
- **Qui va relire** : skippable, ou reformulé en "à quoi je veux que ce code ressemble dans 6 mois quand j'y reviendrai". C'est la forme solo de la pression sociale du code review.
- **Contraintes et interdits** reste pertinent : même seul, on a des choix assumés ("pas de dépendance lourde ici", "je ne touche pas au dossier X tant que je n'ai pas refait les tests").

**Un `PROJECT_CONTEXT.md` de projet perso est souvent plus court** (une demi-page suffit). C'est normal, pas un problème. L'objectif reste le même : un document que tu recolles en début de chat pour éviter de redémarrer de zéro.

Si tu travailles sur plusieurs projets perso en parallèle, **un fichier par projet** — même règle qu'en entreprise. Ne pas mélanger.

## Articulation avec les autres skills

- Si `grill-me` se déclenche ensuite pour cadrer une tâche précise : **il peut skipper son axe "contexte technique"** puisque le `PROJECT_CONTEXT.md` collé dans la conversation le couvre déjà. Renvoyer à ce fichier plutôt que reposer les questions.
- Si `self-review` se déclenche sur du code produit : **utiliser le `PROJECT_CONTEXT.md` collé dans la conversation** comme référence pour l'axe "cohérence avec le projet" — conventions, contraintes, dépendances interdites.
- Si `bug-hunt` se déclenche sur un diagnostic : **utiliser le `PROJECT_CONTEXT.md`** pour l'axe "cohérence avec le projet" de la review de patch (style, conventions, dépendances).

## Règles

- **Ne rien inventer.** Un "à clarifier" honnête vaut mieux qu'une hypothèse déguisée en fait.
- **Rester pragmatique.** Une page lisible vite > 20 pages exhaustives.
- **Itérer.** La v1 sera incomplète. C'est attendu, pas un problème.
- **Contredire si pertinent.** Si l'utilisateur annonce une convention que le code contredit, ou une stack qui semble incohérente avec son objectif, le signaler comme un collègue le ferait — pas comme un prof.

## Confidentialité

Avant de partager du code d'entreprise ou des infos projet, rappeler (une fois, pas à chaque message) à l'utilisateur de vérifier :
- La politique de son entreprise sur l'usage de LLM externes.
- L'existence éventuelle de comptes Claude dédiés (Claude for Work, API avec data retention désactivée).
- Les éléments sous NDA ou classifiés à exclure.
