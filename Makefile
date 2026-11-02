# Variables
VENV = .venv
PYTHON = $(VENV)/bin/python
PIP = $(VENV)/bin/pip

.PHONY: all setup clean

# Règle par défaut
all: setup

# Création du venv et installation des paquets
setup: $(VENV)/bin/activate

$(VENV)/bin/activate: packages.txt
	@echo "Création de l'environnement virtuel..."
	python3 -m venv $(VENV)
	@echo "Mise à jour de pip..."
	$(PIP) install --upgrade pip
	@echo "Installation des dépendances à partir de packages.txt..."
	$(PIP) install -r packages.txt
	@touch $(VENV)/bin/activate

# Nettoyage de l'environnement virtuel
clean:
	@echo "Suppression de l'environnement virtuel..."
	rm -rf $(VENV)