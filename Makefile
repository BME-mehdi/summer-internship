# Makefile — portes de qualité du poste de travail d'anesthésie virtuel.
#
# Cibles (§ 4) : verifier | demo | etudes | rapport | mutation | nettoyer.
# L'outillage s'appuie sur `uv` (ADR-005). Les cibles sans écran n'exigent
# jamais Qt : le groupe `ihm` n'est installé que pour la démonstration.

PY := python
UV := uv

.PHONY: aide verifier lint typage tests invariants demo etudes figures rapport memoire mutation nettoyer installer

aide:
	@echo "Cibles disponibles :"
	@echo "  installer  — synchronise l'environnement (base + verif)"
	@echo "  verifier   — lint + typage + tests + invariants (porte principale)"
	@echo "  demo       — lance l'IHM (nécessite le groupe ihm)"
	@echo "  etudes     — exécute les études scriptées sans écran"
	@echo "  figures    — génère les figures de publication (nécessite matplotlib)"
	@echo "  rapport    — assemble le rapport final"
	@echo "  memoire    — assemble le mémoire de thèse (corps + figures + biblio)"
	@echo "  mutation   — test de mutation du noyau"
	@echo "  nettoyer   — supprime les artefacts transitoires"

installer:
	$(UV) sync --extra verif

verifier: lint typage tests
	@echo "Porte de vérification : OK"

lint:
	$(UV) run ruff check respirateur ihm bancs verification tests etudes

typage:
	$(UV) run mypy

tests:
	$(UV) run pytest

invariants:
	@echo "Invariants continus vérifiés dans la suite de tests (M3+)."

demo:
	$(UV) run --extra ihm $(PY) -m ihm.application

etudes:
	$(UV) run --extra etudes $(PY) -m etudes

figures:
	$(UV) run --extra etudes $(PY) -m etudes.figures

rapport:
	$(UV) run --extra etudes $(PY) -m etudes.rapport

memoire:
	$(UV) run --extra etudes $(PY) -m etudes.memoire

mutation:
	$(UV) run --extra verif mutmut run

nettoyer:
	find . -type d -name '__pycache__' -prune -exec rm -rf {} +
	find . -type d -name '.pytest_cache' -prune -exec rm -rf {} +
	find . -type d -name '.mypy_cache' -prune -exec rm -rf {} +
	find . -type d -name '.ruff_cache' -prune -exec rm -rf {} +
	rm -rf .mutmut-cache htmlcov .coverage
