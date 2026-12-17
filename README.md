# One card dungeun

## Télécharger

[Télécharger le ZIP (les deux wheels et le script de lancement)](https://codefirst.iut.uca.fr/gitlab/IUT_INF63/projets-etudiants/OneCardDungeon/one-card-dungeon/-/jobs/artifacts/main/raw/dist/one-card-dungeon.zip?job=bundle_wheels)

Le lien pointe vers la dernière version construite sur `main`.

## Conventions

variable : snake_case 
fonction : snake_case
classe : PascalCase
dossier : camelCase

## Vues

Les nouvelles vues se construisent avec des nodes (`ComposedView`, `Node`, `Observable`) : fonctionnement, schémas et exemples dans [ocd_app/src/ocd_app/ui/README.md](ocd_app/src/ocd_app/ui/README.md).

Debug du redraw : **F3** dans l'app (ou `OCD_DEBUG_REDRAW=1`) fait clignoter chaque zone redessinée (vert = petite zone, rouge = écran entier).

## pygame-ce

Le projet utilise [pygame-ce](https://pyga.me), le fork maintenu de pygame (même `import pygame`). Il ne peut pas cohabiter avec `pygame` dans le même venv : après avoir récupéré ce changement, recréer le venv avec `make clean && make`.

## Tests fonctionnels

`ocd_app/tests/functional/` joue des parcours complets comme un joueur (vraies vues, vraie navigation, sans fenêtre) avec `AppDriver` : `click(position)`, `press(K_ESCAPE)`, `wait(ms)`... Chaque étape vérifie aussi que la vue pousse bien tous les pixels qu'elle change (voir `RedrawCheck`).
## API REST

La documentation du filtrage, de `getAll`, de la pagination et des repositories
SQL est disponible dans [ocd_api_rest/README.md](ocd_api_rest/README.md).

## Lancer en local (multijoueur compris)

Tout tourne sur le poste : la base PostgreSQL, le stockage SeaweedFS (dans la VM
VDN), l'API REST (comptes et sauvegardes), le serveur multijoueur et deux jeux.
Chaque bloc numerote se lance dans son propre terminal, depuis la racine du
depot ; ceux marques « reste ouvert » doivent le rester. Les details (VDN,
variables, base) sont dans [ocd_api_rest/README.md](ocd_api_rest/README.md).

### 0. Une seule fois

Installer les dependances (a refaire apres chaque pull) :

```bash
make
```

Creer le fichier `.env` a la racine (ignore par git) :

```bash
AUTH_SECRET_KEY=<cle-de-signature-des-tokens>
SEAWEEDFS3_ACCESS_KEY=<votre-cle-d-acces>
SEAWEEDFS3_SECRET_KEY=<votre-cle-secrete>
```

`AUTH_SECRET_KEY` doit etre longue et aleatoire :
`python3 -c "import secrets; print(secrets.token_urlsafe(64))"`.

Creer la base PostgreSQL locale (le port 5432 est deja pris sur les postes de
l'IUT, d'ou le 5433) :

```bash
PG=/usr/lib/postgresql/15/bin
D=~/.local/share/ocd-postgres
echo ocd > /tmp/pw && $PG/initdb -D $D -U ocd --pwfile=/tmp/pw -A scram-sha-256 -E UTF8 && rm /tmp/pw
$PG/pg_ctl -D $D -l $D/server.log -o "-p 5433 -k /tmp -c listen_addresses=localhost" start
PGPASSWORD=ocd $PG/createdb -h localhost -p 5433 -U ocd ocd
```

### 1. Base PostgreSQL

Apres un redemarrage du poste :

```bash
/usr/lib/postgresql/15/bin/pg_ctl -D ~/.local/share/ocd-postgres -l ~/.local/share/ocd-postgres/server.log -o "-p 5433 -k /tmp -c listen_addresses=localhost" start
```

L'API cree les tables a son demarrage, mais ne les modifie pas : apres un
changement des entites (colonne renommee...), supprimer les tables pour qu'elles
soient recreees (les comptes et les sauvegardes sont perdus) :

```bash
PGPASSWORD=ocd psql -h localhost -p 5433 -U ocd ocd -c "drop table if exists save; drop table if exists refreshtoken; drop table if exists player;"
```

### 2. Stockage SeaweedFS (VDN) — reste ouvert

```bash
vdn-start debian-1
vdn-ssh root@debian-1 "date -u -s '$(date -u +%Y-%m-%dT%H:%M:%S)'"
vdn-ssh root@debian-1 'mkdir -p /root/one-card-dungeon/ocd_storage'
vdn-scp compose.yaml root@debian-1:/root/one-card-dungeon/compose.yaml
vdn-scp ocd_storage/Dockerfile root@debian-1:/root/one-card-dungeon/ocd_storage/Dockerfile
vdn-scp .env root@debian-1:/root/one-card-dungeon/.env
vdn-ssh root@debian-1 'cd /root/one-card-dungeon && docker-compose up -d --build'
vdn-ssh -N -L 127.0.0.1:8333:127.0.0.1:8333 root@debian-1
```

`vdn-start` ouvre la console de la VM dans une nouvelle fenetre : attendre
qu'elle ait fini de demarrer (`vdn-ssh root@debian-1 uptime` repond) avant les
lignes suivantes. La deuxieme ligne remet la VM a l'heure : sans elle, SeaweedFS repond `403`
(`RequestTimeTooSkewed`) et l'API ne demarre pas. La derniere ligne ouvre le
port 8333 vers la VM et doit rester ouverte. Si la VM tourne deja, seules la
remise a l'heure, `docker-compose up -d` et le port forward sont utiles.

### 3. API REST (port 3000) — reste ouvert

```bash
set -a; source .env; set +a
export DATABASE_URL=postgresql://ocd:ocd@localhost:5433/ocd
export SEAWEEDFS3_ENDPOINT_URL=http://localhost:8333
export SEAWEEDFS3_BUCKET=one-card-dungeon
export no_proxy=localhost,127.0.0.1
cd ocd_api_rest/src && ../../.venv/bin/python -m uvicorn ocd_api_rest.main:app --port 3000
```

Elle est prete quand elle affiche `Application startup complete`. Swagger :
http://localhost:3000/docs.

### 4. Serveur multijoueur (port 8000) — reste ouvert

```bash
set -a; source .env; set +a
export no_proxy=localhost,127.0.0.1
.venv/bin/python -m uvicorn main:app --app-dir ocd_api_websocket/src --host 127.0.0.1 --port 8000
```

Il verifie les tokens des joueurs avec la meme `AUTH_SECRET_KEY` que l'API :
sans elle, il refuse toutes les connexions.

### 5. et 6. Deux jeux — restent ouverts

Lancer ce bloc deux fois, dans deux terminaux, un par joueur :

```bash
export OCD_API_URL=http://localhost:3000
export OCD_GAME_SERVER_URL=http://127.0.0.1:8000
export OCD_GAME_SOCKET_URL=ws://127.0.0.1:8000
export no_proxy=localhost,127.0.0.1
.venv/bin/one-card-dungeon
```

Sans `OCD_GAME_SERVER_URL` et `OCD_GAME_SOCKET_URL`, le jeu utilise le serveur
multijoueur deploye. `no_proxy` est obligatoire a l'IUT : sinon la connexion au
serveur local passe par le proxy et echoue.

Dans le jeu : creer un compte dans chaque fenetre (le `_` est interdit dans les
pseudos), inviter l'autre joueur depuis l'icone de profil, puis le chef d'equipe
lance New Game ou Load Game. Seul le chef sauvegarde (« Save and exit ») ; le
joueur 2 revient alors au menu. Si un jeu crashe (fermer la fenetre ou tuer le
processus en pleine partie), la copie de crash de la partie apparait dans Load
Game avec `CRASH`.

### 7. Verifier la base

```bash
PGPASSWORD=ocd psql -h localhost -p 5433 -U ocd ocd -c "select id, username from player;" -c "select id, name, path, id_player_1, id_player_2, is_crash, id_base_save, saved_at from save order by id desc;"
```

### Tout arreter

`Ctrl+C` dans les terminaux 2 a 6, puis :

```bash
vdn-ssh root@debian-1 'cd /root/one-card-dungeon && docker-compose down'
vdn-halt debian-1
/usr/lib/postgresql/15/bin/pg_ctl -D ~/.local/share/ocd-postgres stop
```

### Verifier le code comme la CI

```bash
.venv/bin/pyright --pythonpath $PWD/.venv/bin/python --createstub socketio
cd ocd_app && ../.venv/bin/pyright --pythonpath $PWD/../.venv/bin/python
```

La premiere commande cree les stubs de `socketio` dans `typings/` (ignore par
git), comme la CI. `--pythonpath` force pyright a utiliser le venv : sinon il
prend le Python du systeme, qui a son propre pygame, et signale des dizaines
d'erreurs qui n'en sont pas.
