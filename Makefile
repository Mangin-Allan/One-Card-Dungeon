# Variables
VENV = .venv
# Interpreteur utilise pour creer le venv (>= 3.11). Surchargeable :
#   make PYTHON_BIN=/chemin/vers/python3.11
PYTHON_BIN ?= python3
PYTHON = $(VENV)/bin/python
PIP = $(VENV)/bin/pip

.PHONY: all setup install-library install-api clean

# Règle par défaut
all: setup

# Création du venv et installation des paquets
setup: $(VENV)/bin/activate install-library install-api

$(VENV)/bin/activate: packages.txt
	@echo "Création de l'environnement virtuel..."
	$(PYTHON_BIN) -m venv $(VENV)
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
	@echo "Installation de ocd_api_rest..."
	$(PIP) install -e ./ocd_api_rest
	@echo "Installation de ocd_api_websocket..."
	$(PIP) install -e ./ocd_api_websocket
# Installation des dépendances de l'API REST
install-api: $(VENV)/bin/activate
	@echo "Installation de l'API REST..."
	$(PIP) install -r ocd_api_rest/requirements.txt pytest httpx2

# Installation des dépendances de l'API websocket
install-api-websocket: $(VENV)/bin/activate
	@echo "Installation de l'API websocket..."
	$(PIP) install -r ocd_api_websocket/requirements.txt
# Nettoyage de l'environnement virtuel
clean:
	@echo "Suppression de l'environnement virtuel..."
	rm -rf $(VENV)

