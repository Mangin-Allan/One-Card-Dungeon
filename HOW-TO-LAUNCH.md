# .whl

## Construire les .whl
- python -m build --wheel --outdir dist ocd_lib
- python -m build --wheel --outdir dist ocd_app

## Lancer avec les .whl
### Manuellement
- pip install --find-links=. *.whl
- one-card-dungeon

### Script
Les commandes de construction ci-dessus placent les wheels dans `dist/`. Depuis la racine du projet, lancer le script avec Bash :

- Linux/macOS : `bash launch-wheels.sh`
- Windows : `bash launch-wheels.sh` depuis Git Bash, MSYS2 ou Cygwin

Le script détecte le système, crée `.venv`, installe les wheels de `dist/`, puis lance `one-card-dungeon`.

# Binaire

## Construire le binaire 
pyinstaller --onefile --windowed --add-data "ocd_app/assets:ocd_app/assets" --collect-data ocd_lib ocd_app/src/ocd_app/app.py

### Pourquoi `--add-data` pour `ocd_app` et `--collect-data` pour `ocd_lib`

Les deux options ne prennent pas les fichiers au même endroit :

- `--collect-data <package>` demande à Python où le package est installé et embarque les fichiers non-Python qu'il y trouve.
- `--add-data "source:destination"` embarque le dossier `source` tel qu'il est dans le dépôt au moment de la construction, à l'emplacement `destination` de l'exécutable.

**`ocd_app` : `--add-data`.** Ses assets sont dans `ocd_app/assets`, hors de `src/ocd_app` qui ne contient que du code. Le `force-include` du `pyproject.toml` les **copie** dans le `.venv` au moment du `pip install -e ocd_app/`, et cette copie ne bouge plus ensuite. Avec `--collect-data ocd_app`, l'exécutable embarquait donc cette copie : une traduction ajoutée depuis le dernier `pip install -e` manquait, et le jeu plantait au lancement (`key ... not defined for language`). Avec `--add-data "ocd_app/assets:ocd_app/assets"`, les assets viennent directement du dépôt et arrivent là où `app.py` les cherche (`files("ocd_app") / "assets"`) : plus rien à réinstaller avant de construire.

**`ocd_lib` : `--collect-data`.** Ses données (génomes, cartes) sont dans `src/ocd_lib`, à côté du code, et l'installation editable pointe directement sur ce dossier : `--collect-data ocd_lib` lit donc toujours les fichiers du dépôt.

**Séparateur `:`** : depuis PyInstaller 6, `--add-data "source:destination"` s'écrit pareil sous Linux, macOS et Windows (avant, Windows voulait `;`).