# .whl

## Construire les .whl
- python -m build --wheel --outdir dist ocd_lib
- python -m build --wheel --outdir dist ocd_app

## Lancer avec les .whl
- pip install --find-links=. *.whl
- one-card-dungeon

# Binaire

## Construire le binaire 
pyinstaller --onefile --windowed --add-data "ocd_app/assets:ocd_app/assets" --collect-data ocd_lib ocd_app/src/ocd_app/app.py

Les assets sont pris dans le dépôt (`--add-data`), pas avec `--collect-data ocd_app` : l'installation editable de `ocd_app` en garde une copie figée dans le `.venv` (le `force-include` du `pyproject.toml`), qui ne suit pas les changements des traductions et des images.