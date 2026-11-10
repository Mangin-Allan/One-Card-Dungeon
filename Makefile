# Variables
VENV = .venv
PYTHON = $(VENV)/bin/python
PIP = $(VENV)/bin/pip

.PHONY: all setup install-library clean demo-end-game

# Règle par défaut
all: setup

# Création du venv et installation des paquets
setup: $(VENV)/bin/activate install-library

$(VENV)/bin/activate: packages.txt
	@echo "Création de l'environnement virtuel..."
	python3 -m venv $(VENV)
	@echo "Mise à jour de pip..."
	$(PIP) install --upgrade pip
	@echo "Installation des dépendances à partir de packages.txt..."
	$(PIP) install -r packages.txt
	@touch $(VENV)/bin/activate

# Installation de la librairie locale en mode editable
install-library: $(VENV)/bin/activate
	@echo "Installation de ocd_lib..."
	$(PIP) install -e ./ocd_lib
	@echo "Installation de ocd_app..."
	$(PIP) install -e ./ocd_app

# Nettoyage de l'environnement virtuel
clean:
	@echo "Suppression de l'environnement virtuel..."
	rm -rf $(VENV)

# Démo de la popup Victoire / Défaite (make demo-end-game WIN=0 pour la défaite)
demo-end-game: $(VENV)/bin/activate
	PYTHONPATH=ocd_app/src $(PYTHON) -m ocd_app.demo_end_game $(if $(filter 0,$(WIN)),defeat,victory)
