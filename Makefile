# Variables
VENV = .venv
PYTHON = $(VENV)/bin/python
PIP = $(VENV)/bin/pip

.PHONY: all setup install-library install-api run-api test-api clean

# Règle par défaut
all: setup

# Création du venv et installation des paquets
setup: $(VENV)/bin/activate install-library install-api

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

# Installation des dépendances de l'API REST
install-api: $(VENV)/bin/activate
	@echo "Installation de l'API REST..."
	$(PIP) install -r ocd_api_rest/requirements.txt pytest httpx2

# Lancement de l'API REST (http://localhost:3000/docs)
run-api: install-api
	cd ocd_api_rest && ../$(PYTHON) -m uvicorn main:app --reload --port 3000

# Tests de l'API REST
test-api: install-api
	cd ocd_api_rest && ../$(PYTHON) -m pytest tests

# Nettoyage de l'environnement virtuel
clean:
	@echo "Suppression de l'environnement virtuel..."
	rm -rf $(VENV)

