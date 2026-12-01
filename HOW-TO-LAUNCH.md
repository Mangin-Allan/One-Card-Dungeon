# .whl

## Construire les .whl
- python -m build --wheel --outdir dist ocd_lib
- python -m build --wheel --outdir dist ocd_app

## Lancer avec les .whl
- pip install --find-links=. *.whl
- one-card-dungeon

# Binaire

## Construire le binaire 
pyinstaller --onefile --windowed --collect-data ocd_app --collect-data ocd_lib ocd_app/src/ocd_app/app.py